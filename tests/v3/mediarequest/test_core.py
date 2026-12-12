"""纯逻辑中的边界：指令解析的歧义、前缀校验、缺集摘要、选季解析、季集合并文本。"""
import pytest

from app.plugins.mediarequest.core import (PICK, Settings, episodes_text, library_summary, parse_command,
                                           parse_seasons)


@pytest.mark.parametrize('text, verb, args', [
    ('#拒绝用户 R3', '拒绝用户', ('R3',)),   # 长动词优先，不能被解析成“拒绝”
    ('#拒绝 3 太老了', '拒绝', ('3', '太老了')),
    ('＃求片 沙丘', '求片', ('沙丘',)),       # 全角前缀
    ('#求片沙丘2', '求片', ('沙丘2',)),        # 动词后不加空格
    ('# 12', PICK, ('12',)),
])
def test_parse_command(text, verb, args):
    """指令解析的歧义与写法变体。"""
    command = parse_command(text)
    assert (command.verb, command.args) == (verb, args)


@pytest.mark.parametrize('text', ['#其他插件的指令', '沙丘', '#', '#1234'])
def test_not_our_command(text):
    """其他插件的 # 指令、普通文字、超长序号都不当成本插件指令。"""
    assert parse_command(text) is None


def test_prefix_must_reach_plugins():
    """前缀不是符号或以 / 开头时，MoviePilot 不会把消息交给插件，设置时直接拒绝。"""
    for prefix in ('/', '求', 'a'):
        with pytest.raises(ValueError):
            Settings.parse({'prefix': prefix})
    assert parse_command('!!求片 x', Settings.parse({'prefix': '!!'}).prefix).verb == '求片'


def test_library_summary_stays_short():
    """几十季的剧只给季数与集数，不逐季列出（企业微信图文摘要有长度上限）；特别篇单独一句。"""
    many = {'seasons': {str(i): {'total': 20, 'episodes': None} for i in range(0, 39)}}
    assert library_summary(many) == '缺 38 季（第1-38季），共 760 集，特别篇也没有'
    few = {'seasons': {'2': {'total': 10, 'episodes': [5, 6, 7, 8]}, '3': {'total': 12, 'episodes': None}}}
    assert library_summary(few) == '第2季缺 E05-E08；第3季全部 12 集'


@pytest.mark.parametrize('text, expected', [
    ('1-3,5', [1, 2, 3, 5]), ('第2季', [2]), ('全部', [1, 2, 3, 5, 6]), ('最新', [6]), ('7', []), ('乱写', []),
])
def test_parse_seasons(text, expected):
    """选季的各种写法；不存在的季与特别篇不会被选上。"""
    assert parse_seasons(text, [0, 1, 2, 3, 5, 6]) == expected


def test_episodes_text_compresses_ranges():
    """集数去重排序后压缩成区间。"""
    assert episodes_text(2, [3, 1, 2, 2, 5, 7, 8]) == '第2季 E01-E03、E05、E07-E08'
    assert episodes_text(None, []) == ''
