"""Module selection, template filtering and verified optional downloads."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.request import urlopen
from zipfile import ZipFile

ASSETS = Path(__file__).resolve().parents[1] / "assets"
LABELS = {
    "backlog": "需求池",
    "versions": "版本迭代",
    "start": "启动访谈",
    "github": "GitHub 协作与 CI",
    "codex": "Codex 配置",
}
REQUIRES = {"versions": {"backlog"}, "start": {"backlog"}}
DEFAULT = {"backlog", "versions", "github", "codex"}
PREFIXES = {
    "backlog": ("docs/backlog/", ".agents/skills/hayu-backlog-skill/"),
    "versions": ("docs/V/", "docs/迭代.md"),
    "start": (".agents/skills/hayu-project-start-skill/",),
    "github": (".github/", "docs/standards/仓库保护.md"),
    "codex": (".codex/",),
}


def owner(path):
    return next((key for key, prefixes in PREFIXES.items() if path.startswith(prefixes)), "core")


def resolve(selection=None):
    if selection is None:
        return set() if (ASSETS / "downloads.json").is_file() else DEFAULT.copy()
    if selection == "all":
        return set(LABELS)
    if isinstance(selection, str):
        selection = selection.split(",")
    if not isinstance(selection, (list, tuple, set, frozenset)) or not all(isinstance(key, str) for key in selection):
        raise ValueError("模块清单格式无效。")
    result = {key.strip() for key in selection} - {"core"}
    unknown = result.difference(LABELS)
    if unknown:
        raise ValueError("未知模块：" + ", ".join(sorted(unknown)) + "。可选 core、all 或 " + ", ".join(LABELS))
    for key, needs in REQUIRES.items():
        if key in result:
            result.update(needs)
    return result


def describe(selected):
    return "项目基础（必装）" + "".join(" · " + label for key, label in LABELS.items() if key in selected)


def missing(selected):
    if not (ASSETS / "downloads.json").is_file():
        return []
    return [key for key in LABELS if key in selected and not (ASSETS / (key+".zip")).is_file()]


def local_only():
    catalog = ASSETS / "downloads.json"
    return catalog.is_file() and not any(
        entry["url"] for entry in json.loads(catalog.read_text(encoding="utf8")).values()
    )


@lru_cache(maxsize=len(LABELS))
def download(url, digest):
    if not url.startswith("https://raw.githubusercontent.com/"):
        raise ValueError("模块来源不正确。")
    try:
        with urlopen(url, timeout=20) as response:
            data = response.read(4 * 1024 * 1024)
    except OSError as exc:
        raise ValueError("模块下载失败。请检查 GitHub 连接，或使用完整离线版。") from exc
    verify_pack(data, digest)
    return data


def verify_pack(data, digest):
    if sha256(data).hexdigest() != digest:
        raise ValueError("模块校验失败。请重新下载同一版本的安装包，或使用完整离线版。")


def unpack(source, selected, files, expected=None):
    with ZipFile(source) as package:
        for item in package.infolist():
            name = item.filename
            parts = name.split("/")
            if any(not s or s in (".", "..") or s.lower()==".git" or "\\" in s or ":" in s for s in parts):
                raise ValueError("模板路径不安全。")
            key = owner(name)
            if expected and key != expected or name in files:
                raise ValueError("模块包含错误或重复路径：" + name)
            if key == "core" or key in selected:
                files[name] = package.read(item)


def templates(selected, online=False):
    files = {}
    catalog = ASSETS / "downloads.json"
    unpack(ASSETS / "project.zip", selected, files, "core" if catalog.exists() else None)
    if catalog.exists():
        entries = json.loads(catalog.read_text(encoding="utf8"))
        if missing(selected) and local_only():
            packs = "、".join(key + ".zip" for key in missing(selected))
            raise ValueError("请从仓库的 modules 目录下载 " + packs + "，原样放入安装器的 assets 文件夹后重新预览。")
        if missing(selected) and not online:
            raise ValueError("选项需要联网，请加 --download 或下载完整离线版。")
        for key in sorted(selected):
            path = ASSETS / (key + ".zip")
            digest = entries[key]["sha256"]
            data = path.read_bytes() if path.is_file() else download(entries[key]["url"], digest)
            verify_pack(data, digest)
            unpack(BytesIO(data), selected, files, key)
    if selected - {owner(path) for path in files}:
        raise ValueError("模板缺少已选模块，请重新下载。")

    # Optional fragments are marked in the templates, never in user-supplied text.
    def render(match):
        return match[2] if match[1] in selected else ""
    for path, data in files.items():
        if path.endswith(".md") and b"<!--if:" in data:
            content = re.sub(r"<!--if:(\w+)-->(.*?)<!--end-->", render, data.decode(), flags=re.S)
            # Dropping a whole optional row must not split a Markdown table.
            content = re.sub(r"(?<=\|)\n{2,}(?=\|)", "\n", content)
            files[path] = re.sub(r"\n{3,}", "\n\n", content).encode()
    return files
