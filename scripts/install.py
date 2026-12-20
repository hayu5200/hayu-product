"""New directories only. The GUI and CLI share all installation logic."""
import argparse
from hashlib import sha256
import json
from datetime import date
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from zipfile import ZipFile, BadZipFile

import modules

ASSETS = modules.ASSETS
CORE = ("目标", "范围", "禁止", "暂缓", "验收")
SECTIONS = (*CORE, "项目简述", "需求", "研究", "决策", "启动提示", "未决事项")


def brief(source):
    if not source:
        return {}
    data = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8-sig")
    parts = re.split(r"^##[ \t]+([^\n]+)\n?", data, flags=re.M)
    fields = {}
    for title, content in zip(parts[1::2], parts[2::2]):
        title = title.strip()
        if title not in SECTIONS or title in fields:
            raise ValueError("启动资料标题重复或无法识别，请按启动资料.md 的二级标题填写。")
        fields[title] = content.strip()
    if not any(fields.values()):
        raise ValueError("未读到启动资料，检查二级标题和内容。")
    return {k: v for k, v in fields.items() if v}


def git(cwd, *args, allow_failure=False):
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    result = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True,
                            encoding="utf-8", errors="replace")
    if result.returncode and not allow_failure:
        raise ValueError("Git 操作失败，请核对 Git 环境和仓库路径。")
    return result.stdout.strip()


def plan(parent, name, values, selection=None, online=False):
    if not parent or not name or not str(parent).strip():
        raise ValueError("请先选择父目录并填写项目名称。")
    base = Path(parent).expanduser().resolve(strict=True)
    if not base.is_dir() or not os.access(base, os.W_OK):
        raise ValueError("请选择可写的本地目录。")
    if (name.strip() != name or name.endswith(".") or len(name)>90
            or re.search(r'[<>:"/\\|?*\x00-\x1f]',name)
            or re.match(r"^(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]|\.git)(?:\.|$)", name, re.I)):
        raise ValueError("项目名称需为有效的单个目录名，不能带路径或保留名。")
    target = base/name
    if os.path.lexists(target):
        raise ValueError("目标已经存在。请另选新目录，已有项目可用 check 检查。")
    if not shutil.which("git"):
        raise ValueError("找不到 Git。")
    if (any((d/".git").exists() for d in (base,*base.parents))
            or git(base, "rev-parse", "--git-dir", allow_failure=True)):
        raise ValueError("父目录位于已有仓库内，请另选仓库之外的本地位置。")
    selected = modules.resolve(selection)
    files = modules.templates(selected, online)
    if not {"AGENTS.md","docs/index.md","scripts/check.py"}.issubset(files):
        raise ValueError("基础模板缺失。")
    def paragraph(k):
        return " ".join(values.get(k, "待确认").splitlines())
    rules = files["AGENTS.md"].decode("utf-8-sig").split("## 工作方式",1)[1]
    files["AGENTS.md"] = f"""# {name} 工作指南

## 项目目标

{paragraph('目标')}

验收条件：{paragraph('验收')}

## 项目边界

- 本期交付：{paragraph('范围')}
- 暂缓：{paragraph('暂缓')}
- 明确禁止：{paragraph('禁止')}
- 当前未决事项见 [产品定义](docs/product/项目.md)，确认前不执行。

## 工作方式{rules}""".encode()
    startup = ["# "+name+" · 启动记录", "[工作指南](../../AGENTS.md) · [项目导航](../index.md)"]
    documents = {"项目简述":"product/项目", "需求":"product/需求",
                 "研究":"research/启动研究", "决策":"decisions/启动决策"}
    for field in SECTIONS:
        if field not in documents:
            if field in CORE or field in values or field == "未决事项":
                startup.extend(["## "+field, values.get(field, "待确认")])
            continue
        if field not in values:
            continue
        dest = documents[field]
        startup.append(f"[{field}](../{dest}.md)")
        path = "docs/"+dest+".md"
        sample = files.get(path)
        if sample:
            files["docs/"+dest+"样稿.md"] = sample
        files[path] = ("# "+field+"\n\n"+values[field]+"\n").encode()
    files["docs/product/启动.md"] = ("\n\n".join(startup)+"\n").encode()
    # The startup page is the original snapshot. Refer to it until triage.
    current = "docs/product/项目.md"
    files[current] += ("\n当前未决事项从[启动记录](启动.md)的未决事项接续。"
                       "梳理后在本页维护最新结论及依据。\n").encode()
    day = date.today()
    label = f"{day.year}年{day.month}月{day.day}日"
    journal = f"项目进展/{day.isoformat()}.md"
    files["docs/progress/" + journal] = f"""# {label} · 项目进展

[按天回看](../Progress.md) · [项目导航](../../index.md)

## 项目初始化

- 写入项目骨架和[启动记录](../../product/启动.md)，尚未筛选需求。
- 下一步核对安装结果、[项目目标与边界](../../../AGENTS.md)和未决事项。
""".encode()
    index = "docs/progress/Progress.md"
    marker = "<!-- 按日期插入记录 -->"
    row = f"""### {label}

| 版本 | 编号 | 主题 | 当天进展 |
| --- | --- | --- | --- |
| — | — | [项目进展]({journal}) | 初始化项目 |"""
    contents = files[index].decode()
    if contents.count(marker) != 1:
        raise ValueError("项目进展索引缺少唯一的日期入口。")
    files[index] = contents.replace(marker, row).encode()
    manifest = {"modules": sorted(selected),
                "files": sorted(k for k, v in files.items() if v.strip() and k != "docs/progress/"+journal)}
    files[".hayu.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2)+"\n").encode()
    return target,files


def verify(project):
    project = Path(project).resolve(strict=True)
    if not (project/".git").is_dir() or Path(git(project, "rev-parse", "--show-toplevel")).resolve()!=project:
        raise ValueError("未确认独立 Git 仓库。")
    # Pre-module releases have no manifest. Only accept their known, unchanged checker.
    legacy = not (project/".hayu.json").exists()
    if legacy:
        selected = modules.DEFAULT
    else:
        manifest = json.loads((project/".hayu.json").read_text(encoding="utf8"))
        selected = modules.resolve(manifest["modules"])
    with ZipFile(ASSETS/"project.zip") as package:
        checks = ["scripts/check.py"]
        if "backlog" in selected:
            checks.append(".agents/skills/hayu-backlog-skill/scripts/backlog.py")
        for key in checks:
            if legacy and key == "scripts/check.py":
                expected = "a697bc82c3e7f1f7f2b8660ff51cc1b3637b121b0f644512a0b4d9af83446366"
            elif key in package.namelist():
                expected = sha256(package.read(key).replace(b"\r\n", b"\n")).hexdigest()
            else:
                expected = json.loads((ASSETS/"downloads.json").read_text(encoding="utf8"))["backlog"]["script"]
            if sha256((project/key).read_bytes().replace(b"\r\n", b"\n")).hexdigest() != expected:
                raise ValueError("项目检查脚本与安装包不同，请先人工审查：" + key)
    proc = subprocess.run([sys.executable, "-I", "-X", "utf8", "-B", "scripts/check.py"],
                          cwd=project, capture_output=True, encoding="utf-8", errors="replace")
    if proc.returncode:
        raise ValueError("基础检查未通过。\n"+proc.stderr[:600])
    return proc.stdout.strip()


def install(parent, name, values, selection=None, online=False):
    target,files = plan(parent,name,values,selection,online)
    target.mkdir()
    try:
        for path, data in files.items():
            dest = target/path
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as out:
                out.write(data)
        git(target,"init","-q","-b","main")
        for path,data in files.items():
            if (target/path).read_bytes()!=data:
                raise ValueError("复制后核对失败："+path)
        result = verify(target)
    except Exception as exc:
        raise ValueError(f"安装未完成，已保留现场 {target}\n{exc}") from exc
    return f"已创建 {target}\n{len(files)} 个文件 · 本地 Git / main · 未提交\n{result}\n"+pending(values)


def pending(values):
    missing = [k for k in CORE if not values.get(k) or "待确认" in values[k] or "〈" in values[k]]
    return "待确认："+"、".join(missing) if missing else "已填写启动要点，仍需核对实际内容。"


def main():
    parser = argparse.ArgumentParser(description="Hayu 项目安装向导")
    parser.add_argument("mode", nargs="?", default="gui", choices=("gui","preview","install","check"))
    parser.add_argument("--parent")
    parser.add_argument("--name")
    parser.add_argument("--brief", help="已脱敏的 Markdown 文件，- 表示标准输入")
    parser.add_argument("--modules", help="core、all 或逗号分隔的模块：" + ",".join(modules.LABELS))
    parser.add_argument("--download", action="store_true", help="允许从 GitHub 下载所选模块并校验")
    args = parser.parse_args()
    if args.mode=="check":
        if not args.parent or not args.name or Path(args.name).name!=args.name or args.name=="..":
            parser.error("check 需要 --parent 和 --name")
        print(verify(Path(args.parent)/args.name))
        return
    selected = modules.resolve(args.modules)
    values = brief(args.brief)
    if args.mode=="gui":
        from wizard import launch
        launch(args, values, plan, install, pending)
    elif args.mode=="preview":
        target, files = plan(args.parent,args.name,values,selected,args.download)
        print(modules.describe(selected))
        print(f"预览 {target} · {len(files)} 个文件，未写入。")
        print("\n".join(sorted(files)))
        print(pending(values))
    else:
        print(install(args.parent,args.name,values,selected,args.download))


if __name__=="__main__":
    try:
        main()
    except (OSError, ValueError, ImportError, BadZipFile) as exc:
        sys.exit(str(exc))
