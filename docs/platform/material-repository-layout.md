# 核心仓库与厂商素材目录

当前先在本地导出可核验的拆分草稿。既有工作区、未合并分支、Git 历史和远端均保留；不自动创建新仓库，不发布 submodule，不部署网站。

## 目录边界

```text
export/
  split-report.json
  core/                              # 将来新建的总仓库
    emu-core/ esp-periph/ esp32*/ ...  # 模拟器、公共外设、板级实现
    web/platform/                    # UI、运行 API、配件行为与总目录
    tools/ tests/ skills/ ...
    config/material-workspace.json   # 素材路径、清单 hash、原始文件收据
    materials/
      waveshare/                     # 其余各厂商使用相同结构
        runtime/                     # 推荐独立 Git / submodule
          controllers/<id>/index.json
          accessories/<id>/index.json
          shared/model-owners.json
          models/<asset-id>/model.json
          knowledge/
          objects/                   # 几何、贴图、照片；SHA-256 命名
          manifest.json
        sources/                     # 可选重建资料 Git / submodule
          controllers/<id>/index.json
          accessories/<id>/index.json
          shared/model-owners.json
          models/<asset-id>/model-plan.json
          objects/                   # CAD、原包和非运行用照片
          manifest.json
      m5stack/ seeed/ lilygo/ cloudzao/ espressif/ common/
    archives/research-evidence/       # 可选研究与验证归档 Git / submodule
```

每个品牌的运行包和来源包都有 `controllers/`、`accessories/`、`shared/`，没有已收录配件时也保留目录和说明。归类依据现有 `products.json`、`accessories.json` 以及有来源依据的 `tools/material-role-overrides.json`，不根据名称中的 Unit、Module 或是否有 CPU 猜测身份。`products` 目录也不直接等于主控：T-Radar 明确归入外接配件；Watch-Keyboard-C3 同时保留 MCU 调试入口与配件素材索引。既有运行时目录与支持范围不因此改变。

主控与配件可以指向同一个模型。例如 Unit C6L U202 同时有独立产品与配件身份：分别保留目录索引和 `catalogRoles`，模型、来源和知识文件保存一份；不把已有固件或支持结论从一种身份复制到另一种。没有专属 3D 模型的配件仍有目录索引，不能用空目录表示已经完成外观适配。

配件的内部固件目标不必成为第二个主控或配件。例如 LCD U120 默认从配件入口使用，既有独立板型仅供内部固件调试；`tools/material-role-overrides.json` 的 `accessoryId` 将它并入已有配件索引的 `internalFirmwareTargets`，保留两组资产引用和来源，不重复计数。

模型目录不是逐 SKU 复制：多个 SKU 的共同模型保留稳定 `asset-id`，`shared/model-owners.json` 记录所有引用者。原产品 ID、配件 ID、模型坐标、控制映射、知识来源及物理验证状态保持原值。

## 推荐的仓库边界

| 内容 | 建议 |
| --- | --- |
| Waveshare、M5Stack、Seeed、LILYGO | 每家先分运行素材与重建资料两个仓库；来源包可按需检出 |
| CloudZao、Espressif、通用素材 | 先保留独立目录；根据增长情况选择留在总仓库，或合并成较小的素材仓库 |
| 大型研究、原始验证证据 | 独立归档仓库；核心保留说明、结果引用及还原工具 |
| CPU、总线、公共外设、板级适配、UI、配件行为、验证工具 | 留在核心；按品牌拆这些实现带来的体积收益很小，且会增加联动 |
| 产品/配件目录、固件选项与更新策略 | 此阶段继续以核心目录 JSON 为准；厂商包的实体索引只是引用，避免同时维护两份定义 |
| 私人 DIY 定义、下载缓存、编译输出、用户 Flash/TF 数据 | 不进入素材包或新总仓库 |

每个导出包当前是普通本地目录，尚无自己的 `.git`。上表是未来 Git 边界，不能把它描述成已经完成 submodule 注册。

## 素材分层与去重

运行包包含模型加载需要的几何、贴图、参考照片、来源收据、许可和知识文件。现有审阅页明确提供的两个原始 STL 下载保留，避免破坏用户入口。来源包包含模型计划、厂家 CAD、原始 ZIP/RAR、以及网页不使用的资料。

相同品牌内 SHA-256 完全相同的内容只存一份。来源包与运行包遇到相同内容时，优先存入运行包，来源清单引用它，使运行包无需检出来源包。不同品牌保持独立，避免为了很小的交叉去重建立隐含依赖。

原始压缩包及解出的 CAD 存在语义上的重复，本轮保留其历史字节和收据；这与完全相同文件的去重分别统计。将来可以把能从固定原包精确恢复的 CAD 改为按需提取，但必须同时调整生成器和原件校验，不能直接删除副本。此阶段不重新网格化、不降低精度、不修改图片，也不改写来源时间或授权。

## 导出与验证

使用包括本地待整合更新的明确提交；导出器拒绝工作树内与该 HEAD 不同的已跟踪文件。它只导出该提交的文件，忽略 untracked、构建产物、补丁下载缓存和 `.git`。

```sh
python3 tools/test-material-workspace.py
python3 tools/material-workspace.py export --destination output/repository-split-new
cd output/repository-split-new/core
python3 tools/material-workspace.py assemble --profile runtime
python3 tools/material-workspace.py verify --profile runtime
# 执行既有模型重建与完整测试前，还原可选来源与证据。
python3 tools/material-workspace.py assemble --profile full
python3 tools/material-workspace.py verify --profile full
```

`runtime` 不需要来源和证据目录存在。`full` 会还原所有已归档逻辑路径，用于现有的离线模型重建和测试。两种配置都生成普通文件，不要求符号链接、运行时 CDN 或动态代理，网页仍可按仓库子路径静态部署。装配前先验证全部对象与既有目标，遇到本地修改立即停止，不覆盖未完成工作。

导出的核心保留原始目录与文件名作为生成路径，模型加载器和现有重建工具无需同时大改。核心 `.gitignore` 排除素材包本体与装配结果，并为原本已跟踪、却会被新索引忽略的文件保留精确例外（例如文档 Logo PNG）；将来注册真实 submodule 后，核心仅记录其 Git 提交。导出核心内的 CI/Pages checkout 增加递归检出与装配；当前老仓库的 workflow 不受影响。

验证层次：先逐文件校验所有原始字节和可执行位，再运行目录/schema 检查、模型加载与离线重建检查，最后检查完整静态发布目录。源几何与发布几何继续使用现有检查器逐字节比较。验证不代表每个厂家固件或实物适配通过。

## 将来建立新总仓库

先把选定素材目录各自建立独立仓库，核对导出清单并取得真实远端 URL、提交 hash。然后在新核心的相应空挂载路径注册 submodule；草稿目录已有 payload，需先将其保存到素材仓库，再注册，不能覆盖它。

例如，核心忽略了普通素材目录，注册时显式使用 `git submodule add --force <真实URL> materials/waveshare/runtime`；再通过 `git submodule status` 和核心索引中的 `160000` 项核对真实注册。保留 optional sources 和 archive 的挂载路径、版本以及装配配置。不要提交包含占位 URL 的 `.gitmodules`。

新总仓库可以从已校验的当前快照开始，不需要迁移旧历史。仍需在最终导出前逐个整合需要保留的本地更新；没有合并进选定提交的其他分支，不会凭空进入新仓库。旧仓库和未合并工作区继续保留，作为恢复与历史查询来源。
