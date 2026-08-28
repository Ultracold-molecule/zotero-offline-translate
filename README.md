# Zotero Offline Translate

一个面向 Zotero 阅读场景的离线英汉翻译插件。选择本地服务时，翻译请求只发送到本机回环地址，由 CPU 上运行的轻量翻译桥接服务完成推理，不需要云端翻译接口或在线 API 密钥。

## 主要特点

- 在 Zotero 阅读器中翻译选中文本，并支持标题、摘要、批注和笔记等已有翻译入口。
- 本地服务只监听 `127.0.0.1`，默认端口为 `39281`；使用 `Local Offline` 时，翻译内容不会发送到远程翻译服务。
- 使用 CTranslate2 的 CPU 推理和 SentencePiece，默认单线程设置，适合没有独立 GPU 的电脑。
- 当前随项目提供英语↔中文两个方向，目标语言以插件设置为准。
- 附带冷原子、量子气体、超冷分子等物理术语表，可在 `offline-bridge/physics-glossary.json` 中维护。
- 这是轻量机器翻译工具，不是大语言模型；长段落、复杂指代和公式周围的语义仍建议人工复核。

## 安装与首次运行

### 1. 安装 Zotero 插件

从仓库的 [dist/zotero-offline-translate-0.1.0.xpi](https://github.com/Ultracold-molecule/zotero-offline-translate/raw/refs/heads/main/dist/zotero-offline-translate-0.1.0.xpi) 下载 `.xpi`，在 Zotero 中打开“工具 → 插件”，点击右上角齿轮，选择“从文件安装插件”。安装完成后按 Zotero 的提示重启。

### 2. 安装本地运行时和模型

在项目根目录打开 PowerShell，执行：

```powershell
.\scripts\setup-offline.ps1 -InstallModels
```

脚本会创建项目目录下的 Python 虚拟环境，安装轻量运行依赖，并把英汉模型放入 `models`。模型只在安装时下载；桥接服务运行期间不会自动联网。

### 3. 启动本地桥接服务

```powershell
.\scripts\start-bridge.ps1
```

保持该窗口运行，然后在 Zotero 的翻译设置中选择 `Local Offline` 服务。可以用下面的命令检查服务：

```powershell
.\scripts\check-bridge.ps1
```

健康检查地址为 `http://127.0.0.1:39281/health`。看到 `ready: true` 且包含 `en->zh`、`zh->en` 即可翻译。

## 使用建议

优先对完整句子或短段落进行翻译，保留原文中的公式、变量名和引用标记。物理领域术语可直接编辑 `offline-bridge/physics-glossary.json`，每条记录可提供标准词和英文别名。修改术语表后重启桥接服务即可生效。

## 项目结构

```text
addon/                    Zotero 插件界面与资源
src/                      插件源码
offline-bridge/           本地 HTTP 翻译桥接服务与物理术语表
scripts/                  Windows 安装、模型下载和启动脚本
models/                   本地模型目录（不随源码仓库提交）
```

## 从源码构建

需要 Node.js、npm 和 Zotero 7/8 兼容的插件构建环境：

```powershell
npm install
npm run build
```

构建生成的 `.xpi` 位于 `build` 目录。发布时将构建产物放入 `dist`；模型文件和运行时环境不应提交到 Git 仓库。

## 限制与隐私

- 当前只覆盖英语↔中文；其他语言需要另行提供模型和适配代码。
- 模型以 CPU 推理为主，首次加载可能需要几秒，翻译速度和表达能力有限。
- `Local Offline` 服务通过本机 `127.0.0.1` 与桥接服务通信；服务不提供局域网访问，也不在运行时下载模型。插件保留其他可选在线服务，但不会在你选择本地服务时调用它们。
- 如果服务没有启动、模型不完整或语言方向不受支持，插件会显示本地服务错误。

## 许可证与来源说明

本项目采用 AGPL-3.0-or-later。项目中保留了适用的许可证和来源说明，详见 [NOTICE.md](NOTICE.md) 与 [LICENSE](LICENSE)。本项目是独立的离线扩展，与 Zotero、任何在线翻译服务或其他项目的维护者不存在隶属关系。

