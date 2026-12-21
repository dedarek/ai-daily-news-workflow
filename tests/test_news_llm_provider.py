from __future__ import annotations

import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import run_live_pipeline as pipeline  # noqa: E402


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()


class LlmProviderTests(unittest.TestCase):
    def test_extract_json_object_accepts_literal_newline_in_string(self) -> None:
        result = pipeline.extract_json_object('{"body": "第一行\n第二行"}')

        self.assertEqual(result, {'body': '第一行\n第二行'})

    def test_extract_json_object_accepts_trailing_comma(self) -> None:
        result = pipeline.extract_json_object('{"body": "正文",}')

        self.assertEqual(result, {'body': '正文'})

    def test_extract_json_object_accepts_normal_json(self) -> None:
        result = pipeline.extract_json_object('{"body": "正常正文"}')

        self.assertEqual(result, {'body': '正常正文'})

    def test_extract_json_object_repairs_fullwidth_structural_punctuation(self) -> None:
        result = pipeline.extract_json_object('{"pass"：true，"issues"：[]}')

        self.assertEqual(result, {'pass': True, 'issues': []})

    def test_extract_json_object_preserves_fullwidth_punctuation_in_strings(self) -> None:
        result = pipeline.extract_json_object(
            '{"pass"：true，"text"："中文，标点：保留"}'
        )

        self.assertEqual(result, {'pass': True, 'text': '中文，标点：保留'})

    def test_podcast_loop_accepts_valid_dialogue_when_review_unavailable(self) -> None:
        dialogue = [{'speaker': 'S1', 'text': '播客内容'}]
        with (
            patch.object(pipeline, 'llm_config', return_value=('https://lenovo.test/v1', ['test-model'])),
            patch.object(
                pipeline,
                'generate_podcast_dialogue_once',
                return_value=(dialogue, {'total_tokens': 5}, 'lenovo:test-model'),
            ),
            patch.object(
                pipeline,
                'review_podcast_dialogue',
                side_effect=RuntimeError('malformed review JSON at char 13'),
            ),
        ):
            result, metadata = pipeline._generate_podcast_dialogue_loop([], 'test-key')

        harness = metadata['harness']
        attempt = metadata['call_details']['podcast_attempts'][0]
        self.assertEqual(result, dialogue)
        self.assertFalse(harness['final_pass'])
        self.assertEqual(
            harness['final_issues'],
            ['podcast review unavailable: malformed review JSON at char 13'],
        )
        self.assertFalse(harness['loop_exhausted'])
        self.assertTrue(harness['review_unavailable'])
        self.assertEqual(attempt['review_model'], 'unavailable')
        self.assertEqual(attempt['review_usage'], {})
        self.assertEqual(pipeline.podcast_advisory_acceptance_issues(result), [])

    def test_extract_json_object_repairs_unescaped_quotes_in_string(self) -> None:
        result = pipeline.extract_json_object(
            '{"body":"Codex和Responses API中引入"持续模式"，允许配置"}'
        )

        self.assertEqual(result, {'body': 'Codex和Responses API中引入"持续模式"，允许配置'})

    def test_extract_json_object_preserves_escaped_quotes_and_sequences(self) -> None:
        result = pipeline.extract_json_object(r'{"body":"已转义的\"引号\"和\n换行"}')

        self.assertEqual(result, {'body': '已转义的"引号"和\n换行'})

    def test_extract_json_object_repairs_ci_log_sample(self) -> None:
        content = ('{"title":"OpenAI发布GPT-6.3 Astra","body":"OpenAI正式发布。'
                   'Codex和Responses API中引入"持续模式"，允许模型对单个请求持续推理数小时，'
                   '在高难度数学问题上得分从67"}')
        result = pipeline.extract_json_object(content)

        self.assertEqual(
            result['body'],
            'OpenAI正式发布。Codex和Responses API中引入"持续模式"，允许模型对单个请求持续推理数小时，'
            '在高难度数学问题上得分从67',
        )

    def test_selection_normalizes_section_labels_and_validates_focus(self) -> None:
        candidate_map = {
            f'https://example.test/{index}': pipeline.Article(
                title=f'news-{index}',
                summary='summary',
                url=f'https://example.test/{index}',
                section='产品发布',
            )
            for index in range(12)
        }
        result = {'selection': [
            {
                'url': f'https://example.test/{index}',
                'section': '今日焦点' if index == 0 else ' 产品发布 ',
            }
            for index in range(12)
        ]}

        selected, issues = pipeline.parse_and_validate_selection(result, candidate_map)

        self.assertEqual(issues, [])
        self.assertEqual(selected[0][1], '🔥 今日焦点')
        self.assertTrue(all(section in pipeline.SECTION_ORDER for _, section in selected))

    def test_selection_accepts_fewer_than_target_when_candidates_are_valid(self) -> None:
        candidate_map = {
            f'https://example.test/{index}': pipeline.Article(
                title=f'news-{index}',
                summary='summary',
                url=f'https://example.test/{index}',
                section='💼 行业动态',
            )
            for index in range(9)
        }
        result = {
            'selection': [
                {'url': url, 'section': '💼 行业动态'}
                for url in candidate_map
            ]
        }

        selected, issues = pipeline.parse_and_validate_selection(result, candidate_map)

        self.assertEqual(len(selected), 9)
        self.assertEqual(issues, [])
        self.assertEqual(selected[0][1], '🔥 今日焦点')

    def test_call_deepseek_retries_only_the_failed_article_stage(self) -> None:
        candidates = [
            pipeline.Article(
                title=f'news-{index}',
                summary='这是一条足够作为降级编辑输入的来源摘要。',
                url=f'https://example.test/{index}',
                section='💼 行业动态',
            )
            for index in range(9)
        ]

        calls = []

        def fake_request(**kwargs):
            task_name = kwargs['task_name']
            if task_name.startswith('selection_'):
                return (
                    {
                        'selection': [
                            {'url': item.url, 'section': '💼 行业动态'}
                            for item in candidates
                        ]
                    },
                    {},
                    'lenovo:test-model',
                )
            if task_name in ('article_draft', 'article_annotation'):
                marker = '输入：\n' if task_name == 'article_draft' else '定稿：\n'
                item, _ = json.JSONDecoder().raw_decode(kwargs['user_prompt'].split(marker)[1])
                call = (task_name, item['url'])
                calls.append(call)
                if task_name == 'article_draft':
                    if item['url'] == candidates[0].url and calls.count(call) == 1:
                        return {'body': None}, {}, 'lenovo:test-model'
                    return {'title': item['title'], 'body': item['source_summary']}, {}, 'lenovo:test-model'
                phrase = '降级编辑输入'
                if item['url'] == candidates[-1].url:
                    if calls.count(call) == 1:
                        phrase = '并非来自正文'
                    else:
                        self.assertIn('候选片段：', kwargs['user_prompt'])
                        return {'choice': 1, 'review': '本篇锐评'}, {}, 'lenovo:test-model'
                return {'highlights': [phrase], 'review': '本篇锐评'}, {}, 'lenovo:test-model'
            if task_name.startswith('issue_merge_'):
                return {'groups': []}, {}, 'lenovo:test-model'
            if task_name == 'section_brief':
                stories = json.loads(kwargs['user_prompt'].split('本栏定稿：\n')[1])
                return {'brief': [{'article_id': stories[0]['article_id'], 'headline': '标题', 'detail': '补充事实'}]}, {}, 'lenovo:test-model'
            if task_name == 'digest_summary':
                return {'summary': '今日新闻摘要'}, {}, 'lenovo:test-model'
            raise AssertionError(f'unexpected task: {task_name}')

        with (
            patch.object(pipeline, 'llm_config', return_value=('https://lenovo.test/v1', ['test-model'])),
            patch.object(pipeline, 'load_recent_titles_for_selection', return_value={}),
            patch.object(pipeline, 'request_deepseek_json', side_effect=fake_request),
            patch.object(pipeline, 'enrich_articles_with_source_text', side_effect=lambda items: items),
            patch.object(
                pipeline,
                'generate_podcast_dialogue',
                return_value=([{'speaker': 'S1', 'text': '播客内容'}], {'calls': 1}),
            ),
        ):
            articles, dialogue, summary, _metadata = pipeline.call_deepseek(
                candidates,
                'test-key',
                '2026-09-01',
            )

        self.assertEqual(len(articles), 9)
        self.assertEqual(len(calls), 20)
        self.assertEqual(calls.count(('article_draft', candidates[0].url)), 2)
        self.assertEqual(calls.count(('article_annotation', candidates[-1].url)), 2)
        self.assertEqual(len(dialogue), 1)
        self.assertEqual(summary['digest_summary'], '今日新闻摘要')
        self.assertEqual([item['section'] for item in summary['brief']], ['🔥 今日焦点', '💼 行业动态'])
        self.assertTrue(all(article.title for article in articles))
        self.assertTrue(all(article.highlight == '降级编辑输入' for article in articles[:-1]))
        self.assertEqual(articles[-1].highlight, candidates[-1].summary.rstrip('。'))

    def test_provider_chain_is_lenovo_only(self) -> None:
        providers = pipeline.llm_provider_chain(
            'https://lenovo.test/v1',
            ['lenovo-model'],
            'lenovo-key',
        )

        self.assertEqual([provider['name'] for provider in providers], ['lenovo'])
        self.assertEqual(providers[0]['models'], ['lenovo-model'])
        self.assertEqual(providers[0]['chat_template_kwargs'], {'enable_thinking': False})

    def test_selection_uses_five_lenovo_only_attempts(self) -> None:
        plan = pipeline.selection_provider_plan(
            'https://lenovo.test/v1',
            ['lenovo-model'],
            'lenovo-key',
        )

        self.assertEqual(plan, [None, None, None, None, None])

    def test_request_uses_lenovo_even_when_nvidia_environment_exists(self) -> None:
        env = {
            'LENOVO_LLM_API_KEY': 'lenovo-key',
            'LENOVO_LLM_BASE_URL': 'https://lenovo.test/v1',
            'LENOVO_LLM_MODELS': 'must-be-ignored',
            'NVIDIA_API_KEY': 'nvidia-key',
            'NVIDIA_LLM_BASE_URL': 'https://nvidia.test/v1',
            'NVIDIA_LLM_MODELS': 'nvidia-model',
            'LLM_STREAM': 'false',
        }
        lenovo_response = FakeResponse(json.dumps({
            'choices': [{
                'message': {'content': '{"selection": []}'},
                'finish_reason': 'stop',
            }],
            'usage': {'total_tokens': 3},
        }).encode('utf-8'))

        with (
            patch.dict(pipeline.os.environ, env, clear=True),
            patch.object(pipeline.ssl, '_create_unverified_context', return_value=None),
            patch.object(pipeline, 'urlopen', return_value=lenovo_response) as mocked_open,
        ):
            endpoint, models = pipeline.llm_config()
            result, usage, model = pipeline.request_deepseek_json(
                endpoint=endpoint,
                models=models,
                api_key=pipeline.llm_api_key(),
                system_prompt='system',
                user_prompt='user',
                task_name='lenovo_only_test',
            )

        self.assertEqual(result, {'selection': []})
        self.assertEqual(usage, {'total_tokens': 3})
        self.assertEqual(model, 'lenovo:qwen38-27b')
        self.assertEqual(mocked_open.call_count, 1)
        request = mocked_open.call_args.args[0]
        self.assertEqual(request.full_url, 'https://lenovo.test/v1/chat/completions')

    def test_nvidia_key_alone_is_not_accepted(self) -> None:
        env = {
            'NVIDIA_API_KEY': 'nvidia-key',
            'OPENCODE_GO_API_KEY': 'nvidia-key',
        }
        with patch.dict(pipeline.os.environ, env, clear=True):
            self.assertEqual(pipeline.llm_api_key(), '')
            self.assertFalse(pipeline.has_any_llm_api_key())

    def test_full_responses_url_uses_input_and_output_text(self) -> None:
        endpoint = 'https://lenovo.test/v1/responses'
        reply = {'status': 'completed', 'usage': {'total_tokens': 17}, 'output': [
            {'type': 'reasoning'}, {'type': 'message', 'content': [{'type': 'output_text', 'text': '{"ok":true}'}]},
        ]}
        with patch.object(pipeline, 'urlopen', return_value=FakeResponse(json.dumps(reply).encode())) as send:
            result, usage, _ = pipeline.request_deepseek_json(endpoint=endpoint, models=['qwen38-27b'],
                api_key='test', system_prompt='编辑', user_prompt='摘要')
        request = send.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, endpoint)
        self.assertEqual(payload['input'][-1]['content'], '摘要')
        self.assertFalse(payload['chat_template_kwargs']['enable_thinking'])
        self.assertNotIn('messages', payload)
        self.assertEqual((result, usage), ({'ok': True}, reply['usage']))

    def test_empty_lenovo_base_url_falls_back_to_default(self) -> None:
        env = {
            'LENOVO_LLM_API_KEY': 'lenovo-key',
            'LENOVO_LLM_BASE_URL': '',
        }
        with patch.dict(pipeline.os.environ, env, clear=True):
            endpoint, _models = pipeline.llm_config()
        self.assertEqual(endpoint, pipeline.DEFAULT_LLM_BASE_URL)

    def test_lenovo_base_url_strips_chat_completions_suffix(self) -> None:
        env = {
            'LENOVO_LLM_BASE_URL': 'https://lenovo.test/v1/chat/completions',
        }
        with patch.dict(pipeline.os.environ, env, clear=True):
            endpoint, _models = pipeline.llm_config()
        self.assertEqual(endpoint, 'https://lenovo.test/v1')


if __name__ == '__main__':
    unittest.main()
