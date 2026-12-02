# 业务模板引用与远端查询

用于把生成的 Home3D 工程交给方案中心做能力编排。标准便携合同、模型和效果绑定仍由设备源包提供；这里查询业务模板身份，不编译或覆盖便携合同，也不选择实际产品或硬件。

## 在业务系统查看

开发环境：[资源中心 → 设备模版管理](https://dev.houzzkit.com/operational/admin/ka7zm6nhe7n)。模板详情中的“源模版 UUID”是模板 ID，“模版 key”是语义标识，来源信息中还有发布 ID。不同环境应分别查询，不从名称猜 UUID。

## 推荐输入

离线测试可以省略 `businessTemplate`；方案中心交付使用 `deliveryTarget: "solution-center"`，必须提供 `businessTemplate.env`。给定目标 `nb` 环境和 **templateKey 或 templateId 之一**，工具通过已配置的 nb 登录只读查询 `plugins_pm_device_templates:list`。

```json
{
  "businessTemplate": {
    "env": "houzzkit-dev",
    "templateKey": "lighting.light.general"
  }
}
```

设备源已声明 `requirementRef.templateKey` 时，可以只提供：

```json
{ "businessTemplate": { "env": "houzzkit-dev" } }
```

工具将使用这个已声明的 key，不按设备名称猜测。如果显式给出模板 UUID，查询结果的 key 仍必须与设备源声明一致；确需更换能力模板，应先审查并更新源包及其合同，不用参数掩盖不匹配。

离线任务不填 `businessTemplate` 时，原有独立设备制作和离线模拟行为保持不变；不能把这种输出标为业务编排就绪。当前环境必须显式指定；账号、token、地址不放入 job 或包。`nb` 不在 PATH 时，操作者可用 `NB_BIN` 指定本机 CLI 路径。

## 单独查询

```sh
node scripts/resolve_template.mjs --env houzzkit-dev --template-key lighting.light.general
node scripts/resolve_template.mjs --env houzzkit-dev --template-id 3a30d06a-6f9a-513b-9b29-fed46b1147ae
```

可加 `--output /path/to/new-reference.json` 保存查询结果，已有文件不会覆盖。CLI 需要现有有效登录和模板读取权限；若失败，核对 `nb env` 与登录状态后再查询，不把凭据写入技能。

工具要求精确唯一、启用、未归档且有正式发布来源的模板，返回：

```json
{
  "schema": "houzzkit.device-template-reference.v1",
  "templateId": "<远端源模版 UUID>",
  "templateKey": "lighting.light.general",
  "publicationId": "sha256:<远端发布摘要>",
  "purpose": "experienceSimulation"
}
```

构建时写入新增设备实例的 `extensions["org.houzzkit.device-template"]`，验收记录保存目标环境及解析结果。独立 `.device.zip` 保持可复用源包；生成的 `.home3d` 带业务引用。查询失败不会生成替代 UUID、选择相似模板或输出关联成功。

## 与业务系统的边界

包里的引用只是输入。方案中心导入时会核对可访问目录中的模板 UUID、key、来源发布及启用状态；绑定证据由业务端刷新并保存。技能不代替这一步，也不自动导入、修改远端数据或发布方案。正式能力合同、便携合同和真实产品型号是不同身份，不能仅因名称相同而等同。


## 整屋交付及已有包补齐

build 提供 `businessTemplate.env` 时会自动核对最终工程的全部设备，而非仅新增实例；历史基础包可用 `businessTemplateMap` 提供下述instances/assets/contracts选择器。独立修复已有整屋包时执行：

```sh
node scripts/business_templates.mjs --input original.home3d --config target.json --output business-ready.home3d
```

`target.json` 使用明确目标环境，工具优先核对实例已有引用和源元数据中的 `templateKey`；历史包可以提供精确选择器：

```json
{
  "env": "houzzkit-dev",
  "instances": {"instance-a": "lighting.light.general"},
  "assets": {"source-asset-id": "openings-shading.curtain.curtain"},
  "contracts": {"source-contract-id": "climate-air.air-conditioning.room-ac"}
}
```

选择器分别匹配原实例ID、源命名空间的assetId、冻结合同id；不是名称模糊匹配。同一实例的所有已声明key须一致，未覆盖设备、未使用的选择器、不可访问模板或身份冲突均停止输出。源key会由build保留在实例的源命名空间，后续批量补齐只需给环境。同类模板只查询一次。工具写新文件，保留原几何/资源/合同/动作/光影，仅重绑定工程摘要及清单。

完整业务引用和包内便携能力都须经编辑器保存、复制、导出及再导入核对。方案中心的模型模拟能力应从服务器验证的包内合同解析，`demo*`命令不能假装为正式硬件模板能力；正式引用不表示真实产品已选型或真实控制已接通。保留全部演示动作时，保存和发布继续执行SDK预检。
