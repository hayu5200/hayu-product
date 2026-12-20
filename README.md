# Hayu Product

这里提供完整离线版。下载并解压到技能目录，文件夹命名为 `hayu-product`，保留其中的 assets 和 scripts。需要先梳理项目想法时，可以配合 [hayu-project-start-skill](https://github.com/hayu5200/hayu-project-start-skill) 使用。

使用 `$hayu-product` 初始化全新项目。先选择 Git 仓库外的父目录，再检查项目名和预览。已有目录会保留原样。准备 Python 3.11+、Git 和 Tk。双击「启动安装.pyw」或从本目录运行下列命令。

```sh
python -B -X utf8 scripts/install.py gui
```

项目规则、基础文档、进展和本地检查始终保留。选「版本迭代」或「启动访谈」会自动勾选需求池。GitHub 协作与 CI、Codex 配置各自可选。改动选项后重新预览。私有仓库的轻量版请先将所需模块 ZIP 放入 assets，保留原名，无需解压。公开仓库的轻量版仅在点击「下载并预览」后联网获取所需模块，离线版可直接安装。命令行示例见[安装步骤](SKILL.md)。

已确认的启动资料可按[启动资料样稿](assets/启动资料.md)脱敏整理。安装后先看项目根目录 AGENTS.md 和 docs/index.md。选择需求池后，在 docs/backlog 查看总清单，使用随项目附带的 hayu-backlog-skill 记录与筛选。项目尚无任务时，按 docs/progress/Progress.md 记录当天的项目进展。项目启动技能完成逐项梳理后，在 2.3 交接需求。单独安装只建结构，不提前入池。首次可演示时再写产品 README。

项目本地初始化为 main，默认没有远程或提交。可用 install.py 的 check 模式复查可信的新项目。[安装步骤](SKILL.md) · [操作边界](agents.md)

为方便核对，部分技能与模板使用中文。用户确认内容后可以改写为英文，并用同一模型和任务实测 token 消耗。

[MIT 许可证](LICENSE)
