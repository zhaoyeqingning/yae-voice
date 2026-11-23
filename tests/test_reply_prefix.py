from reply_prefix import ReplyPrefixSplitter


def test_splitter_emits_user_after_blank_line():
    splitter = ReplyPrefixSplitter()
    events = splitter.push("你好世界\n\n嗯，我在。")
    assert [(e.kind, e.text) for e in events] == [
        ("user", "你好世界"),
        ("assistant", "嗯，我在。"),
    ]
    assert splitter.finish() == []


def test_splitter_streams_across_chunks():
    splitter = ReplyPrefixSplitter()
    assert splitter.push("转写一") == []
    assert [(e.kind, e.text) for e in splitter.push("行\n")] == []
    events = splitter.push("\n后半段。")
    assert [(e.kind, e.text) for e in events] == [
        ("user", "转写一行"),
        ("assistant", "后半段。"),
    ]


def test_splitter_finish_without_blank_line():
    splitter = ReplyPrefixSplitter()
    assert splitter.push("语音内容。\n好。") == []
    events = splitter.finish()
    assert [(e.kind, e.text) for e in events] == [
        ("user", "语音内容。"),
        ("assistant", "好。"),
    ]
