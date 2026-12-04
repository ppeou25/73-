# 73ML SaveEditor Mobile（Android）

本工程是对 `73ML_SaveEditor_v8.1.1_全球员自选创建版_修复BUG.py` 的 Android 触屏移植。它保留原版 UI 无关的 `SaveModel` 核心、内置 Schema 6 模板和世界数据库，使用 Kivy 重做移动端 UI。

## 移植结构

- `main.py`：Kivy 手机界面、页面导航、Android Storage Access Framework 文件导入/导出。
- `mobile_core.py`：从 v8.1.1 原文件提取的 UI 无关核心，包含原版存档解析、JSON/gzip 解码、校验、保存重读、球员/球队目录、能力修改、技巧、财务、赛季、教练、签约、阵容与新档创建逻辑。
- `buildozer.spec`：Android APK 打包配置（API 35，最低 API 24，NDK API 24，ARM64 + ARM32）。
- `.github/workflows/android.yml`：GitHub Actions 云端构建流程。
- `ci/prepare_android_ndk.sh`：为 NDK r25b 的 `lib64/clang` 布局建立 `lib` 兼容别名，解决 python-for-android libthorvg recipe 查找 `libomp.so` 时的路径问题。
- `tests/`：核心模型和新档创建回归测试。

## 已移植到手机 UI 的页面

- 概览、打开存档、撤销、保存/导出。
- 手动创建：180 支球队选择；按联赛/俱乐部筛选 6109 名世界球员；整队勾选/取消；单人勾选；创建时编辑 OVR、CA、PA、26 项基础能力、13 项位置熟练度；支持手动新增球员名单。
- 球员：搜索、勾选、批量能力编辑、全队强化、等级、技巧和位置熟练度操作。
- 技巧：`_skills` 与 `additional_skill_id` 分开编辑。
- 签约：候选球员筛选、合同年限、周薪、转会费、签入能力模式、技巧模式、阵容槽位。
- 财务：转会资金、工资预算、经理钱包。
- 赛季：积分、排名、胜平负、荣誉。
- 教练：当前/全部教练战术最大化、经理能力修改。
- 阵容、生涯培养、经纪人：记录浏览；具体字段可用高级 JSON 路径编辑器修改。
- 高级：按 JSON 路径读取和修改任意存档字段。

## 本地验证

```bash
python -m py_compile main.py mobile_core.py
pytest -q tests/test_core.py
```

核心测试覆盖：内置目录 180 支球队/6109 名球员、默认阵容创建、99 名跨库球员能力定制、13 项位置熟练度、保存与独立重读。核心测试不等于 Android UI/SAF 真机测试。

## GitHub Actions 云端构建

将工程提交到 GitHub 仓库的 `main` 分支后，可在 Actions 页面运行 `Build 73ML Android APK`，也可由 push 自动触发。构建成功后，在对应 workflow run 的 Artifacts 中下载 `73ML-Android-APK-and-build-log`，其中包含 debug APK 和构建日志。

构建环境：Ubuntu 22.04、JDK 17、Python 3.10、Android API 35、NDK r25b（25.2.9519653）、NDK API 24、ARM64 + ARM32。构建前会为 NDK 的 `lib64/clang` 目录建立 `lib` 兼容别名，以匹配当前 python-for-android `libthorvg` recipe 的路径查找规则。

## 注意

1. Android 文件导入/导出使用系统文件选择器（SAF），无需直接访问整个共享存储。
2. 新存档首次导入游戏前，请保留原始存档备份。
3. 原版对部分世界球员的参数模板生成行为保持不变；没有源数据的真实能力/技巧不会被虚构成真实球员原始数据。
4. 目前阵容/培养/经纪人页面提供浏览和高级字段编辑，不是桌面版每个 Treeview 专用操作的逐像素复刻。
5. 当前工程源码和核心测试通过，不代表 APK 已编译成功，也不代表已完成 Android 真机验证。最终以 GitHub Actions 构建结果和真机测试为准。