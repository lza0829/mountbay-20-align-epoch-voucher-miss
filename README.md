# 载界（mountbay）

系统与底层 · 操作系统/内核 · 挂载子系统模拟  
前端 http://127.0.0.1:7200 · 接口 http://127.0.0.1:12200

```bash
docker compose up -d --build
```

## 02 · 传播切换撕裂（busy-tear-align）

private → shared 切换与对端占忙/卸载并发时的失败闭账：

- **切换记账**：本端先落新传播，同事务写对端投影（停在切换前值、标未齐）与切换审计行（前传播/后传播/对端名空间键/提交时刻）。
- **异步对齐**：`POST /mnt/{号}/prop/align` 把投影推进到本端值；对齐前载界验标未齐，未齐不得当已共享卸挂。
- **失败闭**：事务内复核忙点闸，占忙/卸载并发则整笔回滚到切换前快照并记回滚审计行，HTTP 409。

接口：`POST /mnt/{号}/prop`（带 `对端名空间键`）、`POST /mnt/{号}/prop/align`、`POST /mnt/{号}/peer-umount`、`GET /mnt/{号}/prop-check`、`GET /切换审计`、`GET /对端投影`。页面：传播切换页展示对齐态（未齐与 pending 同色码）。

夹具：`fixtures/ns-a.json`（本端）、`fixtures/ns-b.json`（对端 + 交错占忙）；`fixtures/02-prop-switch-busy-tear/` 登记场景口径，禁复用 ripple 预置。

测试（成功/失败断言分文件）：

```bash
cd backend && pytest tests -q
```
