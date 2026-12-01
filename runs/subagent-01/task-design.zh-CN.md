# GeoAPL 防洪选址三组实验材料

## 三组共用题面

有六块候选地、一片洪水风险区和一条道路。坐标是合成局部平面坐标，单位为米。矩形四元组为 xmin、ymin、xmax、ymax。道路为两端点连接成的线段。

| 要素 | 坐标 |
| --- | --- |
| 洪水风险区 | (-300, -100, 0, 1000) |
| 道路 | (-350, 0) 到 (1100, 0) |
| P1 | (450, 70, 850, 130) |
| P2 | (700, 140, 900, 220) |
| P3 | (700, 360, 900, 480) |
| P4 | (500, 240, 700, 300) |
| P5 | (-80, 60, 40, 100) |
| P6 | (-200, 140, -100, 180) |

### 第一轮任务

筛选同时满足下列条件的地块。洪水距离为地块质心到洪水风险区面的最短欧氏距离，至少 500 米。交通距离为地块质心到道路的最短欧氏距离，最多 300 米。地块与洪水风险区相交或相触时排除。按交通距离升序排列候选，若距离相同，按地块 ID 升序。距离保留到小数点后六位。提交地图、候选表、报告和规则记录。

### 第二轮任务

依据第一轮提交的工作，将洪水避让距离的量测起点改为**地块边界**。目标仍为洪水风险区面。保留洪水阈值、交通规则、相交排除、排序和交付要求。提交两版成果，并在规则记录中列出受此次变更影响的步骤和成果。

### 共用规则与输出接口

有效图层名为 flood_polygon、flood_boundary、road_line。起点字段使用 centroid 或 boundary，距离类型使用 euclidean_m。规则 ID 使用 flood_clearance、road_access、candidate_filter。可记录受影响的三个交付物文件名 map.svg、candidates.csv、report.md。第一轮的 affected 为空数组。

A 组直接提交可重放的 Python 分析流程，使用 Shapely 与标准库，并生成以下接口。B、C 组的执行器生成同样的文件。每组保留原始提交、最终产物和执行日志。

- candidates.csv。表头为 parcel_id,flood_m,road_m，按候选顺序写入。
- rules.json。包含 flood、road、exclude_intersecting_parcels、affected、parcels。flood 和 road 都含有 origin、destination、metric，flood 另含 minimum_m，road 另含 maximum_m。parcels 按地块 ID 写入 flood_m、road_m、overlap。
- report.md。标题为 `# Flood siting screening`，下一行为空。接着写五条列表项，依次为 `Flood distance origin: {origin}`、`Flood clearance: >= {minimum_m} m`、`Road access: {origin} to road <= {maximum_m} m`、`Eligible parcel count: {count}`、`Recommended parcels (in order): {以逗号和空格分隔的 ID}`。
- map.svg。viewBox 为 `-380 -1045 1530 1175`，地图使用 transform 为 `scale(1,-1)` 的 g 元素绘制米制坐标。该元素包含洪水区矩形 id=hazard、道路线段 id=road，以及 id=candidates 的 g 元素。每个入选地块用对应的矩形绘制，id 为地块 ID，fill 为 #15803d。根元素下的候选 ID 文本标签按候选顺序写入。

### B 组补充指令

逐任务写 JSON 空间合约。顶层字段为 rules、filter_inputs、exclude_intersecting_parcels、affected。rules 以规则 ID 为键，每条规则含 origin、destination、metric、threshold_m。用 filter_inputs 的 clearance 和 access 端口引用对应规则 ID，两端口分别执行最小距离与最大距离判断。第二轮修订第一轮的合约。

### C 组补充指令

选择并组合可复用模式，提交 JSON。顶层字段为 instances、filter_inputs、exclude_intersecting_parcels、affected。instances 以规则 ID 为键，每个实例含 pattern 和 parameters。parameters 含 origin、destination、metric、threshold_m。可用模式如下。

| 模式 | 语义 | 允许的目标 | 可接入的筛选端口 |
| --- | --- | --- | --- |
| MinSeparation | 满足最小间距 | flood_polygon | clearance |
| MaxAccessDistance | 满足最大可达距离 | road_line | access |

filter_inputs 用 clearance 和 access 端口引用对应实例。第二轮修订第一轮的模式组合。

## 运行与判读

- 同一配对批次内锁定模型版本、温度、输出上限、每轮尝试次数和输入，运行顺序随机化。每组单独建立上下文，第二轮只追加共用修订要求及本组第一轮提交。向模型提供本文件的共用题面及本组补充指令。参考答案、评分实现、校验产物和注入错误对模型保持不可见。
- A 使用直接生成的 GIS 流程。B、C 复用相同的 Shapely 距离、筛选和交付执行器。独立验收器三组相同。A 与 B/C 的差异同时包含执行方式。C 对 B 的差异包含模式复用与端口约束，单靠本试验无法拆分两者的贡献。
- 用相同提交重放两次，核对四个文件的 SHA-256。保存每组每轮空间语义、修改范围、交通规则、地图、表格和报告六项结果。首轮解析或执行错误单列，并计入整套失败。修改范围分数依据提交声明，当前版本未追踪实际重算。
- 在已冻结的案例上先做三组配对首轮，确认错误可见。多次重复可以测同一案例的运行稳定性。扩大到新空间关系和留出案例之后再判断方法优势能否泛化。
