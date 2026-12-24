![听见 Tingjian · 陪你听见自己。闭眼的侧脸融入青绿山水，湖上一叶小舟泛起涟漪。](cover.jpg)

# 听见 Tingjian

**一个可以从一句“有点累”开始的中文 AI 心理陪伴助手。**

听见是为 Codex 设计的 Skill。你可以直接倾诉，和它梳理一件反复挂心的事，或排练一场难开口的对话。还没决定要不要说自己的事？先用虚构故事试聊。

**个人非商业使用和学习免费，商业用途须事先取得书面授权。** 详见[使用许可](LICENSE)。

## 第一次使用

这是一款在 Codex 中使用的技能。无需配置加密笔记，就能开始试聊。

### 直接在 Codex 中安装

复制下面这段话发给 Codex。

> 请用 skill-installer 安装听见。技能目录是 https://github.com/flow0001/-Tingjian-/tree/main/tingjian-github/tingjian ，请将它安装到个人技能目录并检查能否识别 $tingjian。若已安装，请先保留原版，不要覆盖。先只使用聊天功能，不运行加密笔记配置脚本，不读取笔记。

### 下载 ZIP 安装或先看示例

1. [下载听见 ZIP](https://github.com/flow0001/-Tingjian-/archive/refs/heads/main.zip) 并解压。也可以从本页上方的 **Code → Download ZIP** 下载。
2. 打开解压后的文件夹，依次进入 `tingjian-github` → `tingjian`。看到 `SKILL.md` 就找对了。双击同一层的 `00-从这里开始.html` 可以离线看四段示例。
3. 在电脑上的 Codex 中打开这个包含 `SKILL.md` 的文件夹，复制入门页里的安装请求并发送。直接安装已成功的用户可以跳过这一步。

### 开始试聊

安装后，在 Codex 中新开一个对话，发送下面这句话。若没有看到听见，可以重启 Codex 再试。

```text
$tingjian 先用一件虚构的小事，演示一下你会怎么陪我聊。
```

你可以回“接着演”，也可以随时换成自己的故事。只发 `$tingjian` 也可以开始。

## 可以怎样聊

| 想做的事 | 可以这样开口 |
| --- | --- |
| 倾诉 | 今天我只想说说，先别问问题，也不用出主意。 |
| 理解自己 | 我明明很累，为什么每次有人请我帮忙，我还是会答应？ |
| 梳理想法 | 领导只回了一个“嗯”，我就觉得自己做错了。陪我做一次 CBT 七栏思维记录，一次问一栏。 |
| 练习沟通 | 我想拒绝周末替班。你演同事，我试着回答。 |
| 留下一个发现 | 帮我拟一句今天最想记下的话，先给我看，等我确认后再保存。 |
| 回顾变化 | 先用虚构数据演示成长时间线，不读取我的笔记。 |

可以随时说“换个话题”“先停一下”或“我不想做练习”。听见提供 AI 心理支持和自我探索，不能替代专业心理咨询、医疗诊断或紧急救助。

## 我的记录放在哪里？

- **普通聊天**无需设置记忆密码或安装 Python。听见默认不自动读写长期笔记。聊天平台可能保留对话及工具调用记录。
- **加密笔记**按需启用。新增、查阅、修改和删除分别听从你的明确指令。密码只在本机窗口或本地时间线页面输入，忘记后无法恢复。不要在聊天中发送密码。
- **个人成长时间线**可以在本地查看。打开 `tingjian-github/tingjian/assets/timeline.html` 即可试用虚构数据。查看自己的记录时，在本机选择加密文件。
- 请勿把个人笔记、密码、真实对话、时间线截图或能识别个人身份的信息提交到仓库、Issues 或 Pull Requests。反馈问题请使用虚构例子。

加密笔记工具面向 macOS 和 Windows，需要 Python 3.11 或更高版本、Tk 和 cryptography。首次配置通常需要联网下载依赖。可以对听见说“帮我准备加密笔记功能，先不要保存任何内容”。具体用法见[记忆与时间线说明](tingjian-github/tingjian/references/memory.md)。

## 项目资料

- [技能说明与对话规则](tingjian-github/tingjian/SKILL.md)
- [虚构场景与质量测试方法](tingjian-github/tingjian/tests/QUALITY.md)
- [第三方来源和许可](tingjian-github/tingjian/THIRD_PARTY_NOTICES.md)

本版为 v3.1，增加了离线新手指南、虚构试聊和六个新手引导测试场景。部分对话方法参考并改编自 CBT Thought Record 和 Mental Health Companion，原项目的许可声明保留在第三方说明中。

## 使用许可与商业合作

学生可以免费用于个人学习、非商业学位研究和日常练习。欢迎分享[项目主页](https://github.com/flow0001/-Tingjian-)。听见的许可仅涉及项目本身，使用 Codex 等服务可能另有费用及条件。

将听见纳入收费课程、付费咨询、商业产品或服务前，请先通过 [Issues](https://github.com/flow0001/-Tingjian-/issues) 联系维护者，说明使用场景和范围并取得书面授权。请勿公开任何私人对话、个人联系方式或未发表的研究材料。

本项目采用[个人非商业使用许可](LICENSE)。第三方内容保留[原有许可](tingjian-github/tingjian/THIRD_PARTY_NOTICES.md)，包括其中的两份 MIT 许可。
