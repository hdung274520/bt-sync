# bt-sync

Tự động sync khóa pairing Bluetooth Classic (loa/tai nghe) một chiều từ **Windows → Ubuntu** khi boot dual-boot trên cùng một máy. Service mount NTFS **chỉ đọc (`ro`)**, trích `LinkKey` bằng `reged -x`, cập nhật BlueZ trước `bluetooth.service`, rồi unmount ngay.

## Build gói `.deb`

```bash
./build-deb.sh
```

File đầu ra: `dist/bt-sync_1.1.0_all.deb`.

## Cài đặt & sử dụng

```bash
sudo apt install ./dist/bt-sync_1.1.0_all.deb
```

### Giao diện đồ họa (khuyên dùng)

Mở **BT Sync** từ menu ứng dụng Ubuntu hoặc chạy `bt-sync-gui`. Giao diện GTK 4 / Libadwaita tự thích ứng Light/Dark, cho phép:
- **Kiểm tra trước** (`Ctrl+R` / `F5`) để xem trạng thái từng loa từ Windows.
- **Đồng bộ ngay** (`Ctrl+S`) chỉ với 1 nút bấm (hỏi mật khẩu qua Polkit).
- Bật/tắt tự chạy khi boot, đổi chế độ lọc thiết bị, và bật tự thêm loa mới từ Windows.

### Dòng lệnh (CLI)

```bash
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
