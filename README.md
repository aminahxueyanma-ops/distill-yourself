# Distill Yourself · 离职交接，把 AI 也交出去

[English](README.en.md)

很多人用 AI 工作了一段时间，到离职交接时才发现：文件好交，AI 里的东西不知道怎么交。几百轮对话、记忆文件、自己写的 skill、AI 帮你做的文档和原型，都挂在你自己的账号和电脑上，人一走就断了。

这个插件把一次完整的交接拆成五个阶段，由 Claude 一步步带你走。每一步都由你拍板，AI 负责查找、分类、起草和核对。

## 五个阶段

1. **理待办**：先不急着写文档。AI 先翻一遍你的资料，列出只有你能回答的问题，每题附上建议。比如资料放哪、谁接哪个项目、范围怎么定、密钥怎么处理。你逐条拍板，后面每一步都按这些答案来。
2. **起草交接文件**：交接文档只当一张地图，写清东西在哪、谁接手、还剩什么。每个状态都回任务系统核对一遍，因为 AI 的记忆会过时。文档里不出现本机路径。
3. **剥离公私**：这一步最容易出事。
   - 先定哪几类资料不能离开：个人资料、真实客户数据、证件、密钥。
   - 其余资料逐个文件夹确认，你说"传"才传。
   - 混在工作资料里的个人内容要挑出来，AI 的记忆里尤其多。挑出的原件移到个人文件夹，复件删掉。
   - 密钥留到最后一天处理：先停用，再删除。
4. **AI 交接**：先盘点你的 AI 资产，再逐类处理。
   - 对话记录不转交，按项目蒸馏成工作笔记，再附一段接手提示词。同事的 AI 读完笔记，就能从你停下的地方接着做。
   - 记忆文件拆开：项目事实写进工作笔记，个人偏好留下。
   - 项目资料做成**知识库插件**。同事装上后直接问，得到结论和原件位置。
   - 每周在用的 skill 和脚本推到团队仓库，指定维护人。
   - 账号下 AI 做的文档、原型、分享链接列成清单，最后一天前检查是否还能打开。
5. **对账收尾**：
   - 名下的票全部改派。
   - 快做完的需求先补完，不给接手人留尾巴。
   - 第一次交接会，大家当场装插件、问一个真实问题。
   - 最后一天清密钥、清本地。

## 安装

**Claude Code**

```
/plugin marketplace add aminahxueyanma-ops/distill-yourself
/plugin install distill-yourself@distill-yourself
```

**Claude（桌面版 / 网页版）**：下载本仓库的 zip，在 Plugins 页面选 Upload a plugin。

装好后对 Claude 说"我要离职了，帮我做交接"。

脚本需要 Python 3.9+。有 Office 或 PDF 文件时，先运行：

```
pip install -r scripts/requirements.txt
```

## 脚本

```
# 盘点 AI 资产：记忆、指令文件、skill、插件、对话数（只列名字和数量，不读内容）
python scripts/build_kb.py ai-inventory --root "<工作文件夹>"

# 扫一遍资料：哪些按文件名排除、哪些内容像密钥（不打印内容）
python scripts/build_kb.py scan "<资料文件夹>"

# 构建知识库插件
python scripts/build_kb.py build "<资料文件夹>" \
  --name alex-projects-knowledge --owner "Alex" \
  --source-label "共享盘: Team/Handover" \
  --notes-dir "work-notes" --map "中文文件夹=ascii-name"

# 补完 index.md 里的 TODO 后打包
python scripts/build_kb.py pack alex-projects-knowledge
```

`build` 做的事：

- 把 Word、Excel、PPT、PDF、drawio、xmind、邮件、HTML 转成可搜索的文字。
- 图片转成 JPG。
- 账号和卡号只留末几位；像密钥的值换成 `[REDACTED]`。
- 所有路径改成英文字符，因为插件安装只认英文字符。
- 生成一份"原文件名 → 知识库文件"的目录。

`examples/demo-source` 是一份虚构的示例资料，可以直接拿来试。

## 插件里有什么

```
skills/distill-yourself/
├── SKILL.md                         五个阶段的流程
└── references/
    ├── separation-checklist.md      公私剥离清单
    ├── ai-handover.md               AI 资产盘点和逐类处理
    ├── work-note-template.md        工作笔记 + 接手提示词模板
    ├── knowledge-plugin.md          知识库插件：构建、打包、自测、分发
    ├── verification-questions.md    插件自测问题
    └── handover-map-template.md     待决定清单、交接地图、最后一天清单
```

## 注意

- 知识库插件是快照。系统现在怎么运作、需求现在怎么定，以任务系统、需求文档和代码为准。
- 打码和密钥检测靠规则匹配，可能漏掉，也可能误报。公私剥离一定要人过一遍；公司有数据规定的，按规定来。
- 发给同事前，确认你有权在团队内分享这些资料。

## License

MIT
