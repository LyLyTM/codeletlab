# codeletlab

Codelet bất đồng bộ phía thiết bị: một lab census exact tự hình thức hoá từ
abstract của [arXiv:2612.38223](https://arxiv.org/abs/2612.38223) —
*Codelets: One Source for Device-Side Asynchronous Execution and Synchronous
Fallback* (Jiangning Liu, Hao Liu, nộp 23/12/2026).

Abstract nói: giao diện bất đồng bộ kiểu CUDA hiện nay do host điều khiển
(host phóng kernel vào stream, ghi event, đồng bộ ở biên). Khi controller
nằm trên thiết bị phát hiện việc hạt mịn một cách động, code điều khiển phía
thiết bị thường là đồng bộ; ứng dụng cần mô hình task bất đồng bộ trên thiết
bị thường phải tự dựng runtime task và quản lý descriptor/argument storage
bằng tay. Bài báo đề xuất codelets: một loại hàm bất đồng bộ `__codelet__`,
controller trên thiết bị dispatch codelet với dependence handler tường minh,
dựng đồ thị phụ thuộc nằm trên thiết bị, rồi join bằng `ac_start` — hoàn
thành phần việc đồ thị mà handler được chọn yêu cầu và nối lại vào luồng
điều khiển đồng bộ của controller. Stub do compiler sinh marshal tham số từ
activation record đồng bộ vào invocation context do runtime quản lý và khôi
phục ở đầu codelet. Cùng một source cũng chạy đồng bộ được, với điều kiện
hạn chế về data race và side effect. Bài báo trình bày mô hình lập trình, kỷ
luật đúng đắn của truyền tham số và luồng điều khiển, mở rộng nhiều
controller, và hỗ trợ cài đặt cần thiết.

Lab này chỉ đọc abstract, **không tái lập** mô hình lập trình, kỷ luật đúng
đắn hay cài đặt của bài gốc. Nó hình thức hoá phần tổ hợp mà abstract chỉ
tới, exact bằng `Fraction` và census liệt kê toàn bộ ở mọi chỗ có thể. Thư
viện chuẩn thuần, không phụ thuộc ngoài.

## Phát hiện chính

1. **Đồ thị phụ thuộc là đối tượng tổ hợp khổng lồ, lịch hợp lệ là lát cắt
   mỏng.** Số DAG có nhãn trên 1..6 nút: 1, 3, 25, 543, 29281, 3781503.
   Với 6 codelet, tỉ lệ hoán vị ngẫu nhiên tôn trọng phụ thuộc: chuỗi 1/720,
   fork-join rộng 4 là 24/720 = 1/30, lưới 3×3 (9 nút) chỉ 42 lịch hợp lệ
   trên 362880 hoán vị = 1/8640. Handler tường minh không phải trang trí:
   gần như mọi thứ tự "tự nhiên" đều sai nếu không có đồ thị.
2. **Join chọn lọc theo handler tiết kiệm đúng phần đồ thị không liên
   quan.** `ac_start(handler)` chỉ chờ handler và tổ tiên của nó. Kỳ vọng
   tỉ lệ đồ thị phải chờ khi handler chọn đều: 6 nút độc lập 1/6, fork-join
   rộng 4 là 5/12 (join một nhánh giữa chờ 2/6 nút thay vì 6/6), lưới 3×3
   là 4/9, chuỗi 6 là 7/12. Join toàn đồ thị luôn chờ 1 — handler càng gần
   nguồn, phần tiết kiệm càng lớn, và chuỗi là trường hợp join chọn lọc
   kém hiệu quả nhất vì mọi nút đều kéo theo gần hết tiền lệ.
3. **Work/span đặt trần cứng cho dispatch bất đồng bộ.** Fork-join rộng 4
   (T1 = 6, Tinf = 3): makespan list-scheduling p = 1, 2, 4, 8 là 6, 4, 3, 3
   — thêm bộ xử lý quá độ rộng không mua thêm gì. Lưới 3×3 (T1 = 9,
   Tinf = 5): 9, 6, 5, 5. Cận Brent cho fork-join p = 2 là [3, 9/2], lịch
   tham lam đạt 4 nằm trong cận.
4. **Marshal tham số: thứ tự trường quyết định byte sao chép, và descriptor
   thủ công chỉ thắng khi tái dùng.** Census 120 hoán vị của trường
   [1, 8, 4, 8, 2] byte (tổng 23): struct 24 byte chỉ 24/120 thứ tự, 32
   byte là 84/120, 40 byte là 12/120; kỳ vọng 156/5 = 31,2 byte — thứ tự
   khai báo ngẫu nhiên phình 30% so với tối ưu. Với tham số 8 byte, marshal
   luôn ít hơn descriptor thủ công (header 16 + 8/tham số) đúng 16 byte mỗi
   lần; nhưng descriptor dựng một lần tái dùng r lần thì hoà vốn ở r = 4
   (một tham số) và r = 2 (bốn tham số) — stub compiler thắng ở dispatch
   một lần, descriptor thắng ở dispatch lặp lại cùng bộ tham số.
5. **Hạn chế race của fallback đồng bộ là thật và đo được.** Census mọi mẫu
   truy cập (mỗi codelet × biến: không chạm/đọc/ghi, 2 biến): chuỗi 3
   codelet race 0/729; kim cương 4 codelet race đúng 5/9 mẫu; 3 codelet
   độc lập race 608/729 ≈ 83%. Fallback đồng bộ tuần tự hoá mọi cặp nên
   race = 0 theo cấu trúc — nhưng cùng lúc vết side-effect quan sát được
   sụp từ 24 (fork-join rộng 4, bất đồng bộ) xuống đúng 1. "Cùng source
   chạy đồng bộ được" mua sự an toàn bằng cách xoá toàn bộ tự do thứ tự;
   điều kiện không-race/không-side-effect trong abstract là đúng cái giá đó.
6. **Nhiều controller: đồ thị càng "phẳng" càng khó chia.** Chia cân bằng
   6 nút cho 2 controller, cắt tối thiểu: chuỗi 1 cạnh, lưới 2×3 là 3,
   fork-join rộng 4 là 4 trên 8 cạnh — một nửa phụ thuộc buộc phải đi qua
   ranh giới controller dù chia khéo nhất. Census toàn bộ 64 cách gán
   fork-join: cắt 4 chiếm 44/64, cắt 0 chỉ 2/64 (dồn hết một phía).
7. **Device dispatch thắng host ở việc hạt mịn — cho tới khi chính
   controller thành nút thắt.** 100 việc độc lập thời lượng 1: host phóng
   nối tiếp (launch 5) tốn 600, device dispatch (0,1/việc, chạy song song)
   tốn 11; chuỗi 100 việc device tốn 1001/10 so với 600 của host. Việc phát
   hiện động theo cây nhị phân, host round-trip 50/tầng so với dispatch tại
   chỗ 1/codelet: sâu 6 device thắng 88 so với 360, nhưng sâu 10 device
   thua 1048 so với 600 — tầng cuối 512 codelet phát nối tiếp qua một
   controller tốn hơn cả round-trip host. Đây là lập luận định lượng cho
   mở rộng nhiều controller trong abstract: một controller duy nhất có
   trần thông lượng dispatch cứng.

## Chạy

```bash
python3 -m unittest discover -s tests   # 23 test
python3 -m benchmarks.bench             # 10 bảng số liệu
```

## Cấu trúc

- `codeletlab/core.py` — census DAG/lịch, work-span/Brent, join handler,
  marshal/padding, race/vết side-effect, phân hoạch controller,
  dispatch host-vs-device.
- `tests/test_codeletlab.py` — 23 test exact.
- `benchmarks/bench.py` — 10 bảng số liệu ở trên.

## English summary

Exact census lab formalised from the abstract of arXiv:2612.38223
(Codelets). Findings: labelled DAGs on 6 nodes number 3,781,503 while a
3×3 grid admits only 42/362880 valid schedules; selective handler join
waits on average 1/6 (independent) to 7/12 (chain) of the graph instead of
all of it; work/span caps fork-join makespan at 3 regardless of processors
past width; argument-struct field order inflates marshalled bytes from 24
to an expected 31.2 (worst 40), and hand-built descriptors only beat
compiler stubs when reused ≥2–4 times; race census over all access patterns
gives 0 (chain), 5/9 (diamond), 608/729 (independent), while synchronous
fallback collapses 24 observable side-effect traces to 1; balanced
2-controller partition cuts at least 4 of 8 fork-join edges; device-side
dispatch beats host launching 11 vs 600 on 100 fine-grained tasks but loses
1048 vs 600 at discovery depth 10, where the single controller's serial
dispatch becomes the bottleneck. Standard library only; 23 exact tests.
