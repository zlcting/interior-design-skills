# 业务模板引用：源包冻结、装配继承

用于面向方案中心的设备资产交付。设备能力、状态、模型和效果由源包提供；正式模板引用标识业务模板身份，不代替真实产品选型，也不把 `demo*` 命令变成正式硬件能力。

## 生成独立设备包

新业务交付 job 使用：

```json
{
  "assetDir": "./lamp-source",
  "outputDir": "./lamp-delivery",
  "deliveryTarget": "solution-center",
  "businessTemplate": {
    "env": "houzzkit-dev",
    "templateKey": "lighting.light.general"
  },
  "placements": [
    {"instanceId":"lamp-a","floorId":"floor-test","roomId":"room-test","placement":"floor","position":[-1,0,0]},
    {"instanceId":"lamp-b","floorId":"floor-test","roomId":"room-test","placement":"floor","position":[1,0,0]}
  ]
}
```

状态模拟源包仍须按[设备包约定](package-contract.md)提供状态/效果场景断言。源包已有 `requirementRef.templateKey` 或完整冻结引用时，`businessTemplate` 只需给 `env`；首次解析可明确给 templateKey 或 templateId 之一，不能按名称猜 UUID。

build 复用已配置的 nb 登录，只读查询目标环境 `plugins_pm_device_templates:list`，要求唯一、启用、未归档且有有效发布来源。随后先生成完整设备 ZIP 并调用锁定 SDK 的 `inspectDeviceAssetPackage` 检查，再装配验证工程，全部通过后才创建输出目录。

独立 `<id>-<version>.device.zip` 的 `device-asset.json` 包含：

```json
{
  "requirementRef": {"templateKey":"lighting.light.general"},
  "extensions": {
    "org.houzzkit.device-template": {
      "schema":"houzzkit.device-template-reference.v1",
      "templateId":"<远端源模板 UUID>",
      "templateKey":"lighting.light.general",
      "publicationId":"sha256:<远端模板发布摘要>",
      "purpose":"experienceSimulation"
    },
    "org.houzzkit.device-template-source": {
      "schema":"houzzkit.device-template-source.v1",
      "environment":"houzzkit-dev"
    }
  }
}
```

这些是设备源入口的业务元数据，不向 SDK 的 model.json 或 device-contract.json 增加私有字段。publicationId 是正式模板来源发布，不是设备 ZIP 自身版本或便携合同摘要；环境字段是显式 nb 环境名，不包含地址、账号或 token。

原 assetDir 全部文件保持不变；完整元数据写入本次新交付 ZIP，能力合同、模型、纹理和文件清单保持原字节。验收 entryDigest 对应实际交付 ZIP 的入口。复用应解包新 ZIP，不能继续把未补齐的旧 assetDir 当成已冻结源。

纯离线资产制作可显式使用 `deliveryTarget: "offline"`；没有正式引用时只证明离线模拟，不标为业务就绪。未指定 deliveryTarget 的旧 job 保留原离线兼容行为。

## 装配与固定版本

将解包后的设备 ZIP 目录作为新 job 的 assetDir。实例从源入口继承完整引用和环境来源，能力合同仍按原摘要冻结。无需在每次放置时重新指定模板 UUID。

- 纯离线重复装配不查询目录，保留源包固定引用，保证可复现。
- 交付方案中心时给目标环境，校验 UUID、key、publicationId 均与冻结引用一致，不把查询结果替换成新版本。
- 目标环境、模板身份或发布摘要变化时停止输出。需要迁移时，复制到新源目录、递增设备 version，审查并移除新副本的两个旧业务扩展，再提供明确的新环境/模板重新生成。原源包与旧交付 ZIP 保留；仅更改 job 参数不能重新绑定已冻结包。
- 最终工程全部设备均须覆盖。已有整屋中的固定引用只校验、不静默升级；没有引用的历史实例可按下节的精确映射补齐。

业务系统应用 Home3D 时再核对可访问目录里的 UUID、key、发布来源及启用状态，映射为方案设备的 deviceTemplateId，并通过现有流程保存绑定证据。技能不改业务库、不发布模板、不关联真实硬件。

本技能 build 的装配路径保证继承；SDK 的设备 ZIP 检查仅证明协议可导入，不表示任意版本编辑器的直接导入/预览路径会透传自定义扩展。当前 SDK 0.3.5 的预览装配不传递这些业务扩展；直接导入该路径需要消费者另行接入。业务交付使用本技能产出的标准 validation.home3d，并另做目标编辑器保存/导出往返验收。

## 历史整屋包补齐

```sh
node scripts/business_templates.mjs --input original.home3d --config target.json --output business-ready.home3d
```

```json
{
  "env":"houzzkit-dev",
  "instances":{"instance-a":"lighting.light.general"},
  "assets":{"source-asset-id":"openings-shading.curtain.curtain"},
  "contracts":{"source-contract-id":"climate-air.air-conditioning.room-ac"}
}
```

选择器匹配原实例 ID、源命名空间 assetId 或冻结合同 id，不做名称模糊匹配。工具核对已有引用及源 templateKey；同一实例全部声明须一致，缺失、冲突、无效或未使用映射均停止输出。已有引用的发布摘要也必须一致。输出为新文件，保留原几何、资源、合同、动作和光影。

## 查询与定位

[DEV 设备模板管理](https://dev.houzzkit.com/operational/admin/ka7zm6nhe7n) 中，“源模板 UUID”是模板 ID，模板 key 是语义标识。单独查询：

```sh
node scripts/resolve_template.mjs --env houzzkit-dev --template-key lighting.light.general
node scripts/resolve_template.mjs --env houzzkit-dev --template-id <源模板UUID>
```

`--output /new-reference.json` 可保存查询结果且不覆盖已有文件；已有有效登录和模板读取权限是前提。NB_BIN 可指定 nb 路径；查询失败不生成替代 UUID 或标记成功。
