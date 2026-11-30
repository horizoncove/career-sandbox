# Hexagon axes (six-way job match)

The official software-engineering evidence template still has eight
requirements (SE-01 … SE-08). Their weights are unchanged and still sum
to **90**. This note only documents how those eight lines are merged
into the six axes drawn on the job-match hexagon. It does not invent a
100-point job total.

## Mapping

| Axis id | Axis name (zh) | Official requirements | Axis weight |
| --- | --- | --- | ---: |
| AX-design | 系统设计 | SE-01 | 15 |
| AX-scale | 规模与性能 | SE-02 | 15 |
| AX-ownership | 职责与协作 | SE-03 + SE-07 | 20 |
| AX-engineering | 工程实践 | SE-04 | 10 |
| AX-incidents | 故障处理 | SE-05 | 15 |
| AX-judgment | 判断与分寸 | SE-06 + SE-08 | 15 |
| **Total** | | | **90** |

## Scoring

Each official requirement is scored from the platform gap report, using
the existing strength scale (protocol 02):

- strong → 100% of that requirement's weight
- medium → 70%
- weak → 30%
- none (缺口, no usable support) → 0%

For a merged axis, the axis score is the sum of its requirement scores.
The axis maximum is the sum of those requirement weights (15+5=20 for
ownership, 10+5=15 for judgment). The six axis maxima still add to 90.

The last table column remains **对照结果**. For a single-requirement
axis it is that requirement's platform state (有证据 / 弱证据 / 缺口).
For a merged axis:

- 有证据 only when every component is 有证据
- 缺口 only when every component is 缺口
- otherwise 弱证据 (partial or mixed), with the component states listed

The hexagon is drawn as each axis's score divided by that axis's own
maximum. Ring labels are percentages of the axis maximum, not a 100-point
job total. The page must keep showing 权重合计 90.
