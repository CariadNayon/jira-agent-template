from scripts import frontend_cache as cache


def _frontend(tmp_path):
    (tmp_path / "package.json").write_text("{}")
    (tmp_path / "package-lock.json").write_text("{}")
    (tmp_path / "client" / "src").mkdir(parents=True)
    (tmp_path / "client" / "src" / "app.tsx").write_text("a")
    (tmp_path / "node_modules").mkdir()
    for out in ("server/dist/index.mjs", "client/dist/index.html"):
        (tmp_path / out).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / out).write_text("built")
    return tmp_path


def test_unchanged_frontend_skips_install_and_build(tmp_path):
    root = _frontend(tmp_path)
    current = cache.fingerprints(root)
    assert cache.needs("install", root, current) and cache.needs("build", root, current)
    cache.mark_done("install", root, current)
    cache.mark_done("build", root, current)
    # Build output and node_modules must not influence the fingerprint.
    (root / "server" / "dist" / "index.mjs").write_text("rebuilt")
    (root / "node_modules" / "x.js").write_text("x")
    again = cache.fingerprints(root)
    assert not cache.needs("install", root, again) and not cache.needs("build", root, again)


def test_changes_trigger_the_right_steps(tmp_path):
    root = _frontend(tmp_path)
    current = cache.fingerprints(root)
    cache.mark_done("install", root, current)
    cache.mark_done("build", root, current)

    (root / "client" / "src" / "app.tsx").write_text("b")
    changed = cache.fingerprints(root)
    assert not cache.needs("install", root, changed) and cache.needs("build", root, changed)

    (root / "package-lock.json").write_text('{"v": 2}')
    changed = cache.fingerprints(root)
    assert cache.needs("install", root, changed)
    cache.mark_done("install", root, changed)
    assert cache.needs("build", root, changed)


def test_missing_output_or_forget_forces_rebuild(tmp_path):
    root = _frontend(tmp_path)
    current = cache.fingerprints(root)
    cache.mark_done("install", root, current)
    cache.mark_done("build", root, current)
    (root / "client" / "dist" / "index.html").unlink()
    assert cache.needs("build", root, current)
    cache.forget(root)
    assert cache.needs("install", root, current)
