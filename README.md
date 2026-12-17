# Deadline 10 外观替换包

把 Thinkbox Deadline 10 客户端在 macOS 上的图标与渲染改成本项目的样式（lucide/SF Symbols 线条图标、Retina 清晰、进度条重绘、若干 UI 小修）。**与机器无关，可在任意 macOS + Deadline 10 客户端复用；客户端升级后重跑一次即可。**

## 获取

```sh
git clone https://github.com/Kamisato-Yuna/deadline-appearance.git
cd deadline-appearance
```

## 快速使用

```sh
sudo sh install.sh                 # 默认 /Applications/Thinkbox/Deadline10
sudo sh install.sh --root /path    # 客户端装在别处
sh verify.sh                       # 只读核对
sudo sh revert.sh                  # 还原上一次安装
```

安装后重启 `DeadlineMonitor10` / `DeadlineWorker10` / `DeadlineLauncher10`（`osascript -e 'tell application "DeadlineMonitor10" to quit'` 再 `open`）。Dock 缓存会自动清；个别情况下 Dock 需要一两分钟才换图。

## 包内结构

```
install.sh / revert.sh / verify.sh   安装、回滚、核对
manifest.json                        资源替换清单（按名字，不按偏移）
assets/                              manifest 用到的二进制（按 sha256 去重）
icons/                               icns、Dock 1024 PNG、菜单栏托盘 PNG
runtime/deadline_hidpi.py            运行时渲染补丁（与版本无关）
runtime/sitecustomize.py             在 Deadline 自带 Python 启动时加载上面的补丁
tools/rcc.py                         pyrcc5 资源 pyc 读写（解析/按名字重写）
tools/apply_resources.py             按 manifest 替换两个资源 pyc
tools/patch_ui_refs.py               把 UI pyc 里 .png 引用改成 .svg，并把 Dock 图标指向磁盘 PNG
tools/build_assets.py                重新生成 manifest+assets（打包维护用）
```

## 它到底改了哪四层

1. **应用图标**：`DeadlineMonitor.icns` / `DeadlineWorker.icns` / `DeadlineLauncher.icns`，以及 `Resources/Deadline{Monitor,Worker,Launcher}Icon.png`（1024 Dock 图标）和 `Deadline{Worker,Launcher}Tray.png`（菜单栏白线条图标）。
2. **Qt 资源里的位图**：`ThinkboxResources.pyc` 268 条、`DeadlineResources.pyc` 35 条，按资源名替换。ThinkboxUI 的 249 个 `.png` 同时改名为 `.svg`（矢量，按需放大不糊）；DeadlineUI 的 18 个 `*_16..128.ico` 换成内含 256px PNG 的单档 ICO。
3. **UI 代码里的引用**：65 个 UI pyc 中把对应 `.png` 引用改成 `.svg`，并把 `Deadline_{Monitor,Worker,Launcher}[_48].ico` 这些 Dock/托盘常量指向磁盘上的 1024 PNG。
4. **运行时补丁**（`deadline_hidpi.py`，进程内生效、不改文件）：
   - `HiDpiStyle`：Qt 5.12 的 `QStyle::drawControl(CE_ToolButtonLabel)` 用 `QIcon::pixmap(iconSize)` 不乘 dpr，图标 16px 放大 2 倍出台阶；改为 `QIcon::paint()` 按设备像素比绘制。
   - `QMenuPlus.paintAction`：Deadline 自绘菜单把物理像素当逻辑像素，Retina 下图标偏左上并被裁；重画时用 `QIcon(option.icon)` 拷贝、16×16 占位排文字、再按同一列几何绘制真图标。
   - `CollapsibleGroupBox.paintEvent`：标题矩形按 style 字体量宽、按控件字体绘制，差几像素切掉尾字（"Status"→"Statu"）；放宽标���矩形修复。
   - `JobProgressBar/TaskProgressBar.paintProgressBar`：改成连续圆角条 + 轻渐变 + 1px 分隔线。
   - 浏览按钮「…」：`RepositoryConnectionForm` 里四个按钮原生尺寸 25×20，macOS 原生样式会画成竖胶囊；在 Show/Polish 后用 `QTimer` 延后 `setFixedSize(34,26)`（同步改会段错误）。

## 客户端升级后

Deadline 升级会覆盖上面第 1–3 层（第 4 层在 site-packages，通常保留）。升级后直接重跑：

```sh
sudo sh install.sh
```

- `apply_resources.py` / `patch_ui_refs.py` 都是**按名字重放**，不依赖文件偏移；新版本里已存在且内容不同的条目会重新替换。
- 输出里的「未匹配」表示新版客户端删掉了该资源，**跳过即可**；大量未匹配才需要更新 manifest（见下）。
- 每次安装都会在 `$ROOT/.deadline-appearance-backup/<时间戳>/` 保留被覆盖的原文件；`revert.sh` 用最近一次。

## 维护：换图标/加资源

1. 把新的 PNG（128px 或 1024px，文件名沿用 Deadline 原资源名）放进生成目录，改好当前机器上的客户端资源。
2. 重新生成清单：
   ```sh
   <deadline>/Resources/python3/python -I tools/build_assets.py
   ```
   它对比 `orig-*` 备份与当前安装，按名字归类「替换 / 改名」并写入 `assets/` 与 `manifest.json`。
3. `install.sh` 与 `verify.sh` 自测通过后再分发。

## 已知边界

- 只对 **Deadline 10 / Qt 5.12 / Python 3.10** 验证过。
- 运行时补丁关闭：环境变量 `DEADLINE_NO_HIDPI_FIX=1`，或删掉 site-packages 里的 `sitecustomize.py`（`deadline_hidpi.py` 留着无副作用）。
- 资源 pyc 重写后是「未压缩存储」，文件会比原版大（Thinkbox 约 2.3MB），不影响加载。
- 修改的是安装目录，需要管理员权限；**不建议**在 Deadline 升级进行中安装。
