# Distill Yourself：离职交接，别忘了你的 AI

[English](README.en.md)

交接文件，大家都会：建个文件夹，写份文档，开几次会。

可如果你这一两年是和 AI 一起干活的，就会发现有一大块东西不知道怎么交：

- 几百轮对话，记着需求是怎么一点点定下来的；
- AI 的记忆里存着项目背景、你的习惯，可能还有不该留下的个人信息；
- 你自己写的 skill 和脚本，团队里有人天天在用；
- AI 帮你做的文档、原型、分享链接，都挂在你的账号下。

人一走，这些就断了。同事新开一个对话，AI 什么都不知道，只能从头问起。

Distill Yourself 是一个 Claude 插件，陪你把整个交接走完，并且把 **AI 那部分** 也交出去。

## AI 那部分怎么交

| 你手里的 | 怎么交 |
|---|---|
| 对话记录 | 原对话不转。按项目提炼成工作笔记，再附一段"接手提示词"。同事把笔记交给自己的 AI，就能从你停下的地方接着干。 |
| AI 的记忆 | 拆开看。项目上的事写进工作笔记；个人偏好和私人信息留给自己，或者删掉。 |
| 项目资料 | 做成知识库插件。同事装上以后直接问"这个规则当初为什么这么定"，它会告诉你结论，还有原件在哪。 |
| 自己写的 skill 和脚本 | 还有人在用的，推到团队仓库，找一个人接着维护。 |
| AI 做的文档、原型、链接 | 列个清单。走之前挨个点开看看，确认你走了别人还能打开。 |

不知道自己攒了多少？插件带了个脚本，能先帮你数一遍：有几份记忆、几个 skill、多少段对话。它只看名字和数量，不读内容。

## 整个交接，分五步走

AI 负责翻资料、分类、起草、核对。拿主意的始终是你。

1. **先列清单，别急着写文档。** AI 先把你的资料翻一遍，把只有你能回答的问题挑出来：资料放哪、哪个项目给谁、密钥怎么办。每个问题它都会附上建议，你挨个拍板就行，后面都照这个来。
2. **写交接文档。** 把它当成一张地图：东西在哪、谁接、还差什么。项目状态要回任务系统再查一遍，AI 记得的不一定是最新的。
3. **分清公私。** 这一步最容易出事。
   - 先说好哪些东西一定不留下：个人资料、真实客户数据、证件、密钥。
   - 剩下的一个文件夹一个文件夹过，你点头了才上传。
   - 工作资料里夹带的私人内容要挑出来，AI 的记忆里尤其多。原件挪回自己的文件夹，副本删掉。
   - 密钥等到最后一天再处理：先停用，再删。
4. **交接 AI。** 就是上面那张表。
5. **收个尾。**
   - 名下的任务都转给接手的人。
   - 差一点就做完的，自己补完再走，别把半截活留给别人。
   - 第一次交接会上，让大家当场装上插件，问一个真问题试试。
   - 最后一天，清密钥，清电脑。

这套流程是我自己离职时和 Claude 一起摸出来的。最费劲的不是文件，是 AI 里那些东西，所以把它整理成了插件。

## 安装

**Claude Code**：两条命令分开输，一条回车执行完再输下一条。

```
/plugin marketplace add aminahxueyanma-ops/distill-yourself
```

```
/plugin install distill-yourself@distill-yourself
```

**Claude 桌面版 / 网页版**：下载本仓库的 zip，在 Plugins 页面选 Upload a plugin。

装好后跟 Claude 说一句"我要离职了，帮我做交接"，它会从第一步带你开始。

脚本需要 Python 3.9 以上。资料里有 Office 或 PDF 文件的话，先装依赖：

```
pip install -r scripts/requirements.txt
```

## 脚本怎么用

```
# 数一数你的 AI 资产：记忆、指令文件、skill、插件、对话（只看名字和数量）
python scripts/build_kb.py ai-inventory --root "<工作文件夹>"

# 扫一遍资料：哪些该排除、哪些像是密钥（不打印内容）
python scripts/build_kb.py scan "<资料文件夹>"

# 做知识库插件
python scripts/build_kb.py build "<资料文件夹>" \
  --name alex-projects-knowledge --owner "Alex" \
  --source-label "共享盘: Team/Handover" \
  --notes-dir "work-notes" --map "中文文件夹=ascii-name"

# 把 index.md 里的 TODO 补完，再打包
python scripts/build_kb.py pack alex-projects-knowledge
```

`build` 会帮你：

- 把 Word、Excel、PPT、PDF、drawio、xmind、邮件、网页转成能搜的文字，图片转成 JPG；
- 账号、卡号只留最后几位，像密钥的内容换成 `[REDACTED]`；
- 把路径都改成英文，插件安装只认英文路径；
- 生成一份目录，对得上原文件名和知识库里的文件。

想先试试手，`examples/demo-source` 里有一份虚构的示例资料。

## 插件里有什么

```
skills/distill-yourself/
├── SKILL.md                         五步流程
└── references/
    ├── separation-checklist.md      分清公私的清单
    ├── ai-handover.md               AI 资产怎么盘点、怎么逐类交
    ├── work-note-template.md        工作笔记和接手提示词模板
    ├── knowledge-plugin.md          知识库插件：怎么做、怎么测、怎么发
    ├── verification-questions.md    发之前拿来考插件的问题
    └── handover-map-template.md     待拍板清单、交接地图、最后一天清单
```

## 几句提醒

- 知识库插件是你走那天的快照。之后系统怎么改、需求怎么变，还是以任务系统、需求文档和代码为准。
- 打码和密钥检测靠规则匹配，会漏，也会误伤。分清公私这一步一定要人亲自过一遍；公司有数据规定的，听公司的。
- 发给同事之前，先确认这些资料你有权在团队里分享。

## License

MIT
