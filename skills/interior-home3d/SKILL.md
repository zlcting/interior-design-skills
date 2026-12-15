---
name: interior-home3d
description: 从统一室内项目模型与同源几何生成可逐对象编辑的标准 .home3d 工程，保留墙体、门窗、房间、家具和灯光，并执行协议、几何与编辑验收。用于交付 Home3D 或业务系统可编辑场景。
---

# Home3D 可编辑工程

交付标准 v4 project `.home3d`，使墙、门窗和家具保持独立对象。先读[输入与导出约定](references/export-contract.md)，再读取[共享项目契约](../interior-orchestrator/references/project-contract.md)中与交付有关的字段。预算、采购和现场状态不作为模型导出的前置条件。

## 输入与准备

- 权威 `model/project.json`、同源 GLB／Blender 文件；已有灯光配置时一并携带。
- 缺少结构模型时转交总控、现状与平面阶段补齐；缺少可追溯家具几何时衔接空间表现阶段。单个整屋 GLB 不足以恢复原生墙、房间和洞口。
- 沿用已选家具精细度、风格和表现预设。生成新几何时遵循现有表现技能，不自行替换家具或默认切为白模。
- 确认稳定对象编号与模型节点标记对应；未知节点需要显式映射，不能靠相似外观猜墙或漏掉家具。

## 导出

在新输出目录执行，保留既有工程与原模型：

```sh
python3 scripts/export_home3d.py /path/to/project \
  --geometry /path/to/project/visuals/white-web-v1/white-web.glb \
  --lighting /path/to/project/visuals/white-web-v1/white-render-config.json \
  --full-source /path/to/project/visuals/white-minimal/interior.blend \
  --out /path/to/project/Home3D-standard-v4
```

目录外使用脚本绝对路径。参数、显式对象映射与运行依赖见[导出约定](references/export-contract.md)。

工具把源毫米/Z-up坐标转换为米制/Y-up，墙转中心线，房间保留分区，门窗保留宿主；家具零件按逻辑对象归组，独立灯具和装饰保留独立实例。墙与地板由原生结构表达，不能重复塞入整屋家具模型。门扇、把手和窗框取同源全高几何，预览低墙不作为真实墙高。

技能生成曲面沿用 `triangle-area-v1` 法线策略，在最终三角网格上生成并验证法线。对可识别的旧版生成沙发软包，拆分时补齐法线策略。未知来源和手工加权法线保留。复用旧工程中的独立家具时，按[导出约定](references/export-contract.md#生成曲面法线与历史资源修复)核对受光并修复异常，保留原文件。

[雾蓝白模 v7](../interior-orchestrator/references/style-library.md#blue-clay-v7)采用浅雾蓝墙、中蓝灰家具、深蓝灰地面、浅青窗与深蓝背景，墙侧面、墙顶和转角都需有灰度层次。墙色唯一来源为总控 `style-presets.json` 的 `white-minimal.colors.wall`；不能只调暗家具、截图或整体曝光。生成白模时，导出器把同源预设的墙/地材质写入标准资源，并分别绑定原生墙/房间的 `materialKey`；仅修改整屋GLB的墙色不足以改变可编辑墙体。自动识别已验证的白模灯光配置或项目明确的白模选择，也可用 `--style white-minimal` 显式指定。

地面沿用同一白模预设的深蓝灰 floor 角色，明度低于墙体和主要软包，避免受光后近白；所有原生房间地面都应绑定该材质。查看器生成的楼板侧面及墙脚露出的顶面也须继承房间地材，不能回退主题白色而留白边。多种地材按实际房间多边形面积累计，覆盖面积最多的显式材质用于共用外沿，各房间保留自身地材。目标客户端须包含此材质继承修复；包内没有独立楼板外沿字段。按[分层验收](references/acceptance.md#楼板外沿颜色)核对实际显色。

更新已有白模时，从项目模型重新生成精细家具、全高门窗、网页 GLB 和匹配的光影配置。单用 `--style white-minimal` 只绑定墙地，无法替换旧家具或恢复背景。家电留给独立设备包，保留明确提供的原始对象。

包内绑定检查与目标页面实际显色分别验收。若家具已变灰但墙仍白，先检查显示端是否覆盖/遗漏标准材质绑定，并记录为消费端视觉未通过；不能凭资源中已有颜色或保存往返成功就判定墙色已生效。具体检查见[分层验收](references/acceptance.md)。

资源使用包内模型与内容摘要；不编造业务 modelVersionId、不写业务系统身份或凭据。包结构、摘要、引用和能力由锁定共用 SDK 处理，不另写验证器或绕过失败检查。

白模实时配置带有效 `white-home3d-v1` 来源和几何摘要时，导出器自动写入完整 `rendering.json`、冻结环境 PNG 和光影能力声明。自动生成的白模光影调用 SDK 的 `applySoftStudioPreset`，将 `soft-studio-v1` 柔和投影、补光及曝光写入文档。自动导出的包默认仅关闭外部地面的投影接收（`ground.receiveShadow: false`），保留外部地面、室内投射/接收阴影和接触AO；显式 `--rendering` 模板按作者原值保留。其他可信配置通过 `--rendering` / `--rendering-assets` 显式提供；没有配置的旧工程保留原路径，不从预设名称猜测灯位、曝光或阴影。输入与严格兼容范围见[光影导出](references/export-contract.md#光影配置导出)。

## 验收与交付

依次执行[分层验收](references/acceptance.md)。SDK通过、对象/几何通过、实际编辑通过和视觉通过分别记录。

交付说明分开标注离线效果图、包内全高结构和目标页面的实际显示。剖切图不能作为导入后默认画面的证据；当前协议的展示边界见[显示视图与原生结构](references/export-contract.md#显示视图与原生结构)，验收保留实际客户端截图。

输出 `project.home3d`、`object-map.json`、`acceptance.json`、逐模型交换记录与实际执行日志。包可通过业务系统“导入可编辑工程”导入，不能用“导入模型”入口重新包成整屋家具。

首次版本及导出工具改动需实际导入目标编辑器，修改一件家具、一段墙和一个门窗，保存、刷新、导出再导入，并检查灯光位置、材质及白模预设。未执行的检查保持 `not_reviewed`；程序通过不等同客户视觉批准。

离线 SDK 0.3.5 默认写入统一 v4 project；旧 v3 工程仍可校验。没有已确认的逻辑设备合同时，`devices.json` 与 `presentation.json` 显式为空；模型灯光照常保留，不从灯具外观推断设备。能力边界见[导出约定](references/export-contract.md#统一-v4-输出)。

SDK支持某能力不代表目标编辑器已实现。当前交付能力限原生直墙/洞口/房间、静态模型、归一化与展示灯光；真实设备控制、动态 effects 和 openingFit 需另行接入，不能删除必需能力声明后冒充兼容。

单件家居设备的独立源包、能力/状态定义及基础模拟装配，使用[设备模型包技能](../interior-device-package/SKILL.md)。本技能现有整屋导出器继续保持空设备文档，直到有显式设备合同与装配任务；不从灯具外观推断逻辑设备。整屋装配了设备且交付方案中心时，从设备源包继承已冻结的完整模板引用，并按目标环境校验；不自动改用最新模板发布。旧设备包缺引用时先按设备技能生成带完整引用的新交付设备包，最终整屋全部设备均须覆盖，不能仅有模板key或包内能力就宣称业务编排就绪。
