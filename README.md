# bt-sync

Tự động sync khóa pairing Bluetooth Classic (loa/tai nghe) một chiều từ **Windows → Ubuntu** khi boot dual-boot trên cùng một máy. Service mount NTFS **chỉ đọc (`ro`)**, trích `LinkKey` bằng `reged -x`, cập nhật BlueZ trước `bluetooth.service`, rồi unmount ngay.

## Build gói `.deb`

```bash
./build-deb.sh
```

File đầu ra: `dist/bt-sync_1.0.0_all.deb`.

## Cài đặt & kiểm tra lần đầu

```bash
sudo apt install ./dist/bt-sync_1.0.0_all.deb
sudo bt-sync --list
sudo bt-sync --dry-run
sudo bt-sync
```

Các lần boot sau, `bt-sync.service` tự chạy trước `bluetooth.service`.

## Cấu hình (`/etc/bt-sync.conf`)

- `WINDOWS_UUID`: để trống để tự tìm phân vùng Windows NTFS, hoặc điền UUID cụ thể (ví dụ `0123456789ABCDEF`).
- `MODE`: `audio` (mặc định — chỉ đồng bộ loa/tai nghe theo class Audio/Video hoặc UUID âm thanh) hoặc `classic` (tất cả BR/EDR).
- `DEVICES`: danh sách MAC cách nhau bởi dấu phẩy (nếu điền sẽ ưu tiên thay cho `MODE`).
- `EXCLUDE`: danh sách MAC cần bỏ qua.
- `CREATE_MISSING`: `true` (tự tạo entry BlueZ nếu đã pair trên Windows nhưng chưa pair trên Ubuntu) hoặc `false`.

## Gỡ cài đặt

```bash
sudo apt remove bt-sync
# hoặc xóa luôn /etc/bt-sync.conf:
sudo apt purge bt-sync
```

## Lưu ý

- Khi thêm loa mới hoặc reset loa: pair trên **Ubuntu** trước (nếu muốn đủ profile), rồi pair lại trên **Windows sau cùng**.
- Nếu Windows bật Fast Startup: ngay sau lần pair loa mới trên Windows, chọn **Restart** sang Ubuntu để Registry được ghi hẳn xuống đĩa.
