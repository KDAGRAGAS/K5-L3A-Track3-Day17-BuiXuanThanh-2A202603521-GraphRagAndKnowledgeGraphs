# Báo cáo Lab Day 17 — Agent Knowledge Base

**Họ tên:** BÙI XUÂN THÀNH · **MSSV:** 2A202603521 · **Provider / model:** `openai`, `gpt-4o-mini` (strong và fast)

## 0. Đọc repo

1. Hệ thống dùng chung `kb.llm.chat()`, cùng model, prompt, giới hạn token; khác ở context. Usage đếm thread-local, `llm.imap()` cộng số liệu worker vào counter của thread gọi — benchmark chỉ tính lượt gọi hệ thống, không tính judge.
2. Trang crawl có `url`, `title`, `section`, `prev`/`next`, `links`, `symbols`, `markdown`, slug. `prev`/`next`/`links` phục vụ crawler, `follow_links` và graph; `symbols` tạo node/cạnh deterministic, seed GraphRAG.
3. Câu hỏi: `single_hop` (13), `multi_hop` (4), `aggregation` (2), `cross_component` (3), `conflict` (1), `unanswerable` (2). Dự đoán trước: flat yếu ở nhiều bước/mâu thuẫn — đúng với mâu thuẫn (flat 0.5 ở q11) nhưng flat lại mạnh ở multi-hop/cross-component.

## 1. Khám phá corpus

| Section | Trang |
|---|---:|
| timeline-js | 24 |
| timeline-react | 21 |
| examples | 13 |
| features | 12 |
| installing | 10 |
| còn lại (basics, best-practices, integrations, about, graph-nexus, site) | 30 |

Corpus: 110 trang, 443,612 ký tự; dài nhất `graph-nexus-timeline-js-api` (41,246 ký tự), ngắn nhất `examples-teammessages` (105 ký tự); 16 trang gần trùng giữa `timeline-react`/`timeline-js`. Trong 266 symbol, `Chart.load` xuất hiện nhiều nhất (12 trang); chỉ 34/110 trang có symbol API.

Retrieval khó vì tài liệu API dài, độ dài trang lệch mạnh, thông tin rải nhiều trang, hai bộ Timeline trùng nội dung. 23/23 câu có gold trong top-6 không có nghĩa mọi gold page được lấy: `fixed` đạt 30/34 gold pages (88%), `heading` 31/34 (91%).

## 2. Chunking, BM25, flat RAG

| Chiến lược | Chunks | Median độ dài | Gold trong top-6 | Gold-page recall |
|---|---:|---:|---:|---:|
| fixed | 499 | 1,200 ký tự | 23/23 câu | 30/34 (88%) |
| heading | 808 | 386 ký tự | 23/23 câu | 31/34 (91%) |

Chi tiết theo câu (từ `out/stats/part2.md`), chọn 5 câu cho thấy khác biệt rõ nhất:

| Câu | Loại | Gold | fixed top-6 | heading top-6 |
|---|---|---|---|---|
| q09 | cross_component | map-mode, combos | 1/2 (rank 2) | 1/2 (rank 1) |
| q10 | cross_component | 3d-view, map-mode | 1/2 (rank 3) | 1/2 (rank 1) |
| q11 | conflict | pdf-export, about-security, third-party-libraries | 2/3 (rank 2) | **3/3** (rank 1) |
| q13 | single_hop | timeline-js-migration | 1/1 (rank 2) | 1/1 (rank 1) |
| q18 | multi_hop | deprecation-process, installing-upgrading | 1/2 (rank 2) | 1/2 (**rank 4**) |

q11 là câu duy nhất có số gold khác nhau giữa hai chiến lược — đây chính là phần chênh lệch 30/34 (88%) so với 31/34 (91%) ở bảng trên: fixed chỉ lấy được 2/3 trang gold, heading lấy đủ 3/3. Ở hạng (rank), heading thường xếp gold cao hơn (q09, q10, q13), nhưng không phải lúc nào cũng thắng: q18 heading lại xếp gold tận rank 4, thấp hơn fixed.

Breadcrumb (vd. `PDF Export > Dependencies`) giữ chủ đề đoạn khi tách khỏi trang gốc. Tokenizer tách dotted/camelCase (`GraphNexus.webGLSupport` → `graph`, `nexus`, `web`, `gl`, `support`) để BM25 khớp cả câu gọi đúng API lẫn câu dùng từ ngắn.

## 3. Agentic loop

| Câu | Bước | Hành động | Lý do dừng |
|---|---:|---|---|
| q01 | 1 | search → answer | Judge chọn answer |
| q14 | 4 | search → follow_links → open_page → search → search | Kẹt: 2 lần search cuối lặp lại cùng truy vấn, không thêm evidence |
| q24 | 3 | search → search → search | Kẹt; không tìm thấy giá license |
| q25 | 1 | search → search | Kẹt; không có hướng dẫn Svelte |

Judge chọn answer ở 13/25 câu, thêm 2 câu dù `sufficient=false`; 10 câu dừng do kẹt. q14: agent theo liên kết, mở trang liên quan, nhưng vẫn lặp truy vấn. So với flat: 2.52 vs 1.00 lời gọi/câu, 2,347 vs 1,000 input tokens/câu, $0.000421 vs $0.000189/câu (~2.23 lần); tổng in+out 2,462 vs 1,066 token/câu.

## 4. Compiled wiki

Wiki sinh 15 dòng `CONFLICT`. Một mâu thuẫn trực tiếp:

> `CONFLICT: "Nexus requires no runtime dependencies." [graph-nexus-installing-installing-graph-nexus] vs "PDF export requires importing PDFKit as a third-party plugin." [graph-nexus-integrations-third-party-libraries]`

Đối chiếu trang gốc xác nhận mâu thuẫn PDF: `pdf-export` nói writer tích hợp sẵn, không cần cài/import; `about-security` và `installing-upgrading` (đánh dấu required) nói cần PDFKit; `third-party-libraries` cũng vậy. Vì vậy q11 cần nêu rõ tài liệu bất nhất, không chọn một phía.

Chi phí index wiki: 132 lời gọi, 187,808 input / 30,431 output tokens, $0.0464. Chạy lại dùng cache, không phát sinh call (594 dòng cache).

## 5. Knowledge graph

| Loại node | Số lượng | Quan hệ / lớp | Số cạnh |
|---|---:|---|---:|
| Symbol | 266 | MENTIONED_IN / derived | 1,446 |
| Value | 243 | RELATED / derived | 1,152 |
| Option | 155 | MENTIONS / deterministic | 434 |
| Feature | 148 | MEMBER_OF / deterministic | 415 (256 cặp node phân biệt) |
| Page | 110 | LINKS_TO / deterministic | 347 |
| Method | 97 | IN_SECTION / deterministic | 110 |
| Component | 72 | NEXT / deterministic | 95 |
| Library | 65 | CONFIGURED_BY / LLM | 395 |
| Event | 43 | REQUIRES / LLM | 170 |
| Section | 11 | DEFAULT_IS / LLM | 154 |
| Object | 11 | PART_OF / LLM | 140 |
| Mode | 10 | Các quan hệ LLM còn lại | 185 |

Tổng graph: 1,231 node, 5,043 cạnh (1,401 deterministic, 1,044 LLM, 2,598 derived). Trong 1,069 triple thô, giữ 1,044 (97.7%); loại 14 do relation ngoài ontology (1.3%), 11 do evidence (1.0%); 26 triple type lạ bị ép thành `Feature`. 464 triple được chấp nhận nhờ ngưỡng trùng ≥70% từ thay vì quote khớp nguyên văn — nguồn false positive đáng kiểm tra.

Ba triple hữu ích: `3D view -[IGNORES]-> map mode` (trang 3D: map mode luôn 2D, `view3d` bị bỏ qua khi map hiển thị); `aggregateLinks -[IGNORES]-> Chart.serialize` (trang aggregate links xác nhận); `Chart.layout -[REQUIRES]-> ready` (hướng dẫn Angular yêu cầu gọi layout trong ready handler).

Triple đáng nghi lọt lưới: `Chart.animateProperties -[ALTERNATIVE_TO]-> Chart.arrange`, evidence "Described in API Signatures · Combos · Map Mode." — quote có thật nên qua overlap, nhưng không chứng minh hai API thay thế nhau: trùng từ không xác minh được quan hệ ngữ nghĩa.

## 6. GraphRAG

q11: seed gồm entity `pdf export`, `export`, `nexus` + trang BM25. Graph context chọn 6 trang, đủ 3/3 gold. Flat top-6 cũng đủ 3 gold nhưng GraphRAG thêm hai trang Timeline export không liên quan. Cả hai đạt 0.5 vì câu trả lời không chỉ ra mâu thuẫn.

Hub cut-off giảm subgraph từ 640 node/2,024 cạnh xuống 324 node/761 cạnh, số trang tới được từ 100 còn 73, nhưng cả hai cấu hình vẫn đủ 3/3 gold trong context (2,155 so với 2,195 token — gần như không đổi). `out/stats/part6.md` tự ghi rõ phần còn thiếu: chất lượng câu trả lời khi bỏ cut-off cần thêm một lệnh `--allow-api` (một LLM call mới, ngoài lượt chạy từ cache); mình chủ động không chạy thêm để không phát sinh chi phí ngoài benchmark. Vì context (gold + số token) gần như giống hệt nhau giữa hai cấu hình, bỏ cut-off khó có thể đổi câu trả lời q11 — hub cut-off 40 vẫn là lựa chọn hợp lý vì giảm 49% node, 62% cạnh mà không đánh đổi gì ở câu này.

## 7. Benchmark

Số liệu từ `out/benchmark.md` / `bench_results.jsonl` (lần chạy hiện tại); cost trung bình tính theo dòng, bảng markdown làm tròn 4 chữ số.

| System | Accuracy | Gold-page recall | Latency (s) | Calls | Tokens in / out | Cost / câu (USD) | Errors |
|---|---:|---:|---:|---:|---:|---:|---:|
| closed_book | 18% | 0% | 2.08 | 1.0 | 52 / 74 | 0.000052 | 0 |
| flat | 88% | 93% | 1.65 | 1.0 | 1,000 / 66 | 0.000189 | 0 |
| agentic | 92% | 92% | 3.47 | 2.5 | 2,347 / 115 | 0.000421 | 0 |
| wiki | 28% | 79% | 1.41 | 1.0 | 880 / 27 | 0.000148 | 0 |
| graph | 88% | 91% | 1.59 | 1.0 | 2,378 / 64 | 0.000394 | 0 |
| hybrid | 82% | 98% | 1.48 | 1.0 | 2,500 / 60 | 0.000411 | 0 |

### Vì sao wiki từ chối 17/23 câu

23 câu có đáp án (bỏ q24, q25). Prompt `ANSWER_SYSTEM` bắt model chỉ dùng context; nếu context không có đáp án, trả lời đúng câu `The documentation does not cover this.`

- 15 câu từ chối nguyên văn, judge shortcut chấm 0 không cần gọi LLM: q01, q02, q03, q04, q05, q06, q08, q09, q10, q12, q14, q15, q19, q21, q22.
- 2 câu từ chối một nửa: q16 (nói serialize bỏ qua aggregate link rồi bảo tài liệu không nói cách khôi phục), q23 (nói combo giúp layout rồi bảo tài liệu không nói arrangement trong combo tròn). Cộng lại 17/23.

Gold-page recall không giải thích việc này: nhiều câu bị từ chối vẫn recall 1.0 (q01, q08, q14, q21, q22) vì `compile_wiki.answer` chỉ đếm slug trong ngoặc vuông của chunk wiki — trang gold được tính "có mặt" dù fact đã mất lúc tóm tắt. Câu sống sót là fact chính sách: q17, q18 đạt 1.

`data/wiki/` vẫn còn đủ 22 trang chủ đề (`.gitkeep` không phải tệp duy nhất trong thư mục), nên mở lại được đúng bài bị cắt. `rendering-performance.md` là trang chứa gold page chung của q01 và q21 (`graph-nexus-integrations-webgl`), nhưng chỉ trích nguồn đó một lần, trong mục *Conflicts and caveats*; không có dòng Key facts nào nêu `GraphNexus.webGLSupport()` (fact q01 cần) hay danh sách ngôn ngữ không hỗ trợ (fact q21 cần). `compile_wiki.answer` vẫn đếm trang "có mặt" vì slug xuất hiện trong dòng CONFLICT đó, nhưng cả hai fact đã bị lọc khỏi Key facts lúc tóm tắt — mất fact mà không mất trích dẫn.

### Điểm hoà vốn khi wiki chỉ đạt 28%

Index wiki $0.0464; mỗi câu rẻ hơn flat ($0.000148 vs $0.000189, chênh $0.000041) → hoà vốn ở ~1,132 câu, chưa tính judge. Nhưng tiết kiệm đến từ câu từ chối 7 token, không từ trả lời đúng: accuracy 28% so với flat 88% (bootstrap: hiệu wiki−flat ≈ −60 điểm, 95% CI −76 đến −42, không chứa 0). 1,132 câu chỉ hoà vốn chi phí, không phải chất lượng.

Graph index $0.0551 nhưng $0.000394/câu, hybrid $0.000411/câu — cả hai đắt hơn flat mỗi câu nên không có mốc hoà vốn theo token.

### Vì sao theo từng loại câu

| Loại | Ai cao nhất | Vì sao, với câu cụ thể |
|---|---|---|
| single_hop (n=13) | graph 96%; flat/agentic 92%; wiki 12% | Fact nằm một trang. q13: graph liệt kê đủ lens + 4 API thay thế (1); flat/agentic gần đủ nhưng thêm claim lệch (0.5). Wiki từ chối 10/13 câu dù trích đúng slug (q01 recall 1.0, điểm 0). |
| multi_hop (n=4) | flat/agentic/graph/hybrid 100%; wiki 62% | Hai fact cùng cụm tài liệu, chunk gốc đủ. q06: flat/graph/hybrid đọc đúng `self-links` (1), wiki từ chối (recall 0). Wiki chỉ sống ở fact chính sách (q17, q18 = 1); q23 = 0.5. |
| aggregation (n=2) | agentic 100%; graph 50%; flat/hybrid/wiki 25% | Phải gom nhiều mục, dừng đúng chỗ. q07: agentic đủ 3 fact (1); flat thiếu betweenness (0.5); graph/hybrid đổi eigencentrality→degree (0.5). q21: xem mục chấm tay — chỉ agentic được judge cho 1 vì tình cờ dừng ở năm mục. |
| cross_component (n=3) | flat/agentic 100%; graph/hybrid 67%; wiki 0% | Phải đối chiếu hai trang. q09, q10: graph/hybrid đều 1. q14: flat/agentic đọc cả migration React và JS, kết luận giống nhau (1); graph/hybrid từ chối. Wiki từ chối cả 3 câu, kể cả q14 dù recall 1.0. |
| conflict (n=1) | flat/wiki/graph/hybrid 50%; agentic 0% | q11: không hệ nào nêu mâu thuẫn. Flat/graph/hybrid/wiki chọn phía "cần PDFKit" dù recall đủ gold (0.5); agentic cũng chọn một phía, judge chấm 0. 15 dòng CONFLICT lúc index không đảm bảo model nêu mâu thuẫn lúc trả lời. |
| unanswerable (n=2) | mọi hệ retrieval 100%; closed_book 0% | q24, q25 không có trong corpus. Retrieval từ chối đúng, judge shortcut cho 1; closed-book bịa câu trả lời nên 0. |

Nhóm n=1/n=2 chỉ mô tả mẫu này, không phải thứ hạng ổn định. Bootstrap 1.000 lần, 95% CI accuracy so với flat: agentic +4đ (chứa 0), graph 0đ (chứa 0), hybrid −6đ (chạm 0), wiki −60đ (−76 đến −42, không chứa 0), closed-book −70đ. Chỉ wiki và closed-book kém flat tách khỏi 0; chênh 4 điểm của agentic là nhiễu.

Recall không giải thích hết accuracy: flat q11 đủ 3/3 gold nhưng 0.5 (không nêu mâu thuẫn); flat q07 đủ gold nhưng thiếu betweenness; ngược chiều, graph q23 = 1 dù recall chỉ 0.33. Wiki: q01 recall 1.0 nhưng vẫn từ chối.

### Kết luận về judge

Generator và judge dùng chung `gpt-4o-mini`. Shortcut từ chối máy móc và đúng: câu trả lời được mà chỉ có "tài liệu không đề cập" bị 0, câu unanswerable có đúng câu đó được 1. LLM-as-judge không đáng tin ở câu dạng "ít nhất N".

**Kiểm tra tay 5 câu**, so với judge của lần chạy cũ (hệ `flat`, điểm lấy từ `out/bench_results.old.jsonl`):

| Câu | Loại | Judge (chạy cũ) | Mình chấm tay | Khớp? |
|---|---|---:|---|---|
| q07 | aggregation | 0.5 | 0.5 — đúng PageRank/eigencentrality, thiếu betweenness | Khớp |
| q11 | conflict | 0.5 | 0.5 — chọn một phía, không nêu mâu thuẫn | Khớp |
| q13 | single_hop | 0.5 | 1.0 — đủ cả 5 fact kỳ vọng, caveat thêm không sai | Lệch |
| q19 | single_hop | 0.5 | 0.5 — đúng nguyên nhân, cú pháp wildcard import chưa chuẩn | Khớp |
| q21 | aggregation | 0.0 | 1.0 — liệt kê đúng 17/17 ngôn ngữ không hỗ trợ | Lệch |

Khớp 3/5. Hai lần lệch cùng hướng: judge trừ điểm câu liệt kê đủ và đúng (q13, q21) — cùng thiên lệch thấy lại ở bảng chấm tay q21 dưới đây (đáp án là bất kỳ năm trong danh sách Indic/Đông Nam Á của trang WebGL):

| Hệ thống | Câu trả lời, tóm tắt | Judge | Mình chấm |
|---|---|---:|---:|
| closed_book | Python, Java, Ruby, C#, PHP | 0 | 0 |
| flat | Đủ 17 ngôn ngữ đúng trên trang WebGL | 0 | 1 |
| agentic | Đúng năm ngôn ngữ: Bangla/Bengali, Hindi, Kannada, Tamil, Urdu | 1 | 1 |
| wiki | Từ chối | 0 | 0 |
| graph | Cùng 17 ngôn ngữ đúng | 0.5 | 1 |
| hybrid | Cùng 17 ngôn ngữ đúng | 0 | 1 |

Khớp judge 3/6, cùng kiểu lệch: judge đọc "at least five" thành trần trên nên phạt danh sách đủ và đúng. Agentic được 1 vì tình cờ dừng ở năm mục, không phải vì đúng hơn. Lỗi rõ hơn là bám chữ "at least" thay vì rubric "đủ fact, không bịa" — accuracy nhóm aggregation (agentic 100%, flat 25%) vì thế bị judge kéo, không chỉ do retrieval.

Giới hạn: 25 câu, một lần chạy (response từ cache), conflict chỉ q11, aggregation chỉ 2 câu. Giá token: `kb/config.py` mặc định là placeholder (strong 2/10 USD mỗi 1M), nhưng `.env` của mình đặt `PRICE_STRONG_IN=0.15`, `PRICE_STRONG_OUT=0.60` — đúng giá niêm yết thật của `gpt-4o-mini`, không phải placeholder. Bootstrap trên tính lại từ `bench_results.jsonl` hiện tại, không dùng khoảng của lần chấm cũ (lúc đó wiki còn 80%).

## 8. Khuyến nghị

Với corpus SDK này, mình chọn heading-based flat RAG làm mặc định: accuracy 88%, gold-page recall 93%, $0.000189/câu, không tốn $0.05 để index. Paired CI không tách agentic hay graph khỏi flat.

Agentic 92% (+4 điểm so với flat, CI vẫn chứa 0) đắt ~2.2 lần ($0.000421, 2.52 lời gọi/câu) — đáng bật cho aggregation: q07 là bằng chứng thật (agentic liệt kê đủ cả 3 centrality measure, flat thiếu betweenness). Không dùng q21 làm lý do — mục chấm tay ở §7 đã chỉ ra agentic được judge cho 1 ở q21 chỉ vì tình cờ dừng ở đúng năm ngôn ngữ, không phải vì đúng hơn flat (flat liệt kê đủ 17/17, mình chấm tay cũng là 1). Không bật agentic cho mọi câu single-hop.

Wiki không dùng để trả lời: accuracy 28%, từ chối 17/23 câu có đáp án, khoảng cách với flat không chứa 0. Mốc ~1,132 câu chỉ hoà vốn tiền token nhờ câu trả lời 7 token, không hoà vốn chất lượng; 15 dòng `CONFLICT` lúc index cũng không cứu q11.

Graph hoà flat ở 88% nhưng đắt gấp đôi mỗi câu, không hoàn $0.0551 theo chênh lệch token. Hybrid recall 98% mà accuracy 82%: thêm chunk không bù fact graph chọn sai (q07) và vẫn từ chối q14. Trước khi đầu tư graph, cần rubric judge không phạt danh sách dài hơn mức "ít nhất N" — q21 cho thấy judge hiện tại tự hạ điểm cả flat, graph và hybrid.
