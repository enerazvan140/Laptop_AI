import main


def test_main_creates_and_shows_window_then_exits_with_app_code(monkeypatch):
    calls = []

    class FakeApplication:
        def __init__(self, args):
            calls.append(("application", args))

        def exec(self):
            return 7

    class FakeWindow:
        def show(self):
            calls.append(("show",))

    monkeypatch.setattr(main, "QApplication", FakeApplication)
    monkeypatch.setattr(main, "LaptopAI", FakeWindow)
    monkeypatch.setattr(main.sys, "argv", ["main.py"])
    monkeypatch.setattr(main.sys, "exit", lambda code: calls.append(("exit", code)))

    main.main()

    assert calls == [
        ("application", ["main.py"]),
        ("show",),
        ("exit", 7),
    ]
