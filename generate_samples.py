#!/usr/bin/env python3
"""生成示例图片文件，用于测试图片整理工具"""

import os
import struct
import zlib
import time
from datetime import datetime
from pathlib import Path


def create_minimal_png(filepath: str, width: int = 10, height: int = 10, color: tuple = (255, 0, 0)):
    """创建最小的 PNG 图片"""
    def make_chunk(chunk_type: bytes, data: bytes) -> bytes:
        chunk = chunk_type + data
        crc = zlib.crc32(chunk) & 0xffffffff
        return struct.pack('>I', len(data)) + chunk + struct.pack('>I', crc)

    signature = b'\x89PNG\r\n\x1a\n'

    ihdr_data = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    ihdr = make_chunk(b'IHDR', ihdr_data)

    raw_data = b''
    for y in range(height):
        raw_data += b'\x00'
        for x in range(width):
            raw_data += bytes(color)

    idat_data = zlib.compress(raw_data)
    idat = make_chunk(b'IDAT', idat_data)

    iend = make_chunk(b'IEND', b'')

    with open(filepath, 'wb') as f:
        f.write(signature + ihdr + idat + iend)


def create_jpeg_with_exif(filepath: str, dt: datetime, width: int = 10, height: int = 10):
    """创建带有 EXIF 信息的 JPEG 图片（最小化构造）"""
    def build_exif_data(dt: datetime) -> bytes:
        dt_str = dt.strftime('%Y:%m:%d %H:%M:%S').encode('ascii') + b'\x00'
        dt_len = len(dt_str)

        tiff_header = b'II'
        tiff_header += struct.pack('<H', 42)
        tiff_header += struct.pack('<I', 8)

        ifd0_offset = 8
        ifd0_num_entries = 2
        ifd0_size = 2 + ifd0_num_entries * 12 + 4

        exif_ifd_offset = ifd0_offset + ifd0_size
        exif_ifd_num_entries = 1
        exif_ifd_size = 2 + exif_ifd_num_entries * 12 + 4

        value_area_offset = exif_ifd_offset + exif_ifd_size
        datetime_offset = value_area_offset
        datetime_original_offset = value_area_offset + dt_len

        ifd0_entries = []
        ifd0_entries.append(struct.pack('<HHII', 0x0132, 2, dt_len, datetime_offset))
        ifd0_entries.append(struct.pack('<HHII', 0x8769, 4, 1, exif_ifd_offset))

        ifd0_data = struct.pack('<H', ifd0_num_entries)
        ifd0_data += b''.join(ifd0_entries)
        ifd0_data += struct.pack('<I', 0)

        exif_ifd_entries = []
        exif_ifd_entries.append(struct.pack('<HHII', 0x9003, 2, dt_len, datetime_original_offset))

        exif_ifd_data = struct.pack('<H', exif_ifd_num_entries)
        exif_ifd_data += b''.join(exif_ifd_entries)
        exif_ifd_data += struct.pack('<I', 0)

        value_data = dt_str + dt_str

        tiff_data = tiff_header + ifd0_data + exif_ifd_data + value_data

        exif_header = b'Exif\x00\x00' + tiff_data

        return exif_header

    soi = b'\xff\xd8'

    exif_data = build_exif_data(dt)
    app1_marker = b'\xff\xe1'
    app1_length = struct.pack('>H', len(exif_data) + 2)
    app1 = app1_marker + app1_length + exif_data

    dqt = b'\xff\xdb\x00C\x00'
    dqt += bytes(range(64))

    sof = b'\xff\xc0\x00\x11\x08'
    sof += struct.pack('>HH', height, width)
    sof += b'\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01'

    dht_dc = b'\xff\xc4\x00\x1f\x00'
    dht_dc += bytes([0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0])
    dht_dc += bytes(range(12))

    dht_ac = b'\xff\xc4\x00\x1f\x10'
    dht_ac += bytes([0, 2, 1, 3, 3, 2, 4, 3, 5, 5, 4, 4, 0, 0, 1, 0x7d])
    dht_ac += bytes(range(12))

    sos = b'\xff\xda\x00\x0c\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00'

    image_data = b'\x00' * 100
    for i in range(len(image_data) - 1, 0, -1):
        if image_data[i] == 0xff:
            image_data = image_data[:i+1] + b'\x00' + image_data[i+1:]

    eoi = b'\xff\xd9'

    jpeg_data = soi + app1 + dqt + sof + dht_dc + dht_ac + sos + image_data + eoi

    with open(filepath, 'wb') as f:
        f.write(jpeg_data)


def set_file_modification_time(filepath: str, dt: datetime):
    """设置文件的修改时间和访问时间"""
    timestamp = time.mktime(dt.timetuple())
    os.utime(filepath, (timestamp, timestamp))


def generate_sample_photos(output_dir: str = 'sample_photos'):
    """生成示例图片文件"""
    base_dir = Path(output_dir)
    base_dir.mkdir(exist_ok=True)

    dates = [
        datetime(2024, 1, 15, 10, 30, 0),
        datetime(2024, 1, 15, 14, 45, 30),
        datetime(2024, 1, 15, 18, 20, 15),
        datetime(2024, 2, 20, 9, 0, 0),
        datetime(2024, 2, 20, 16, 30, 45),
        datetime(2024, 3, 10, 12, 0, 0),
    ]

    subdir = base_dir / 'vacation'
    subdir.mkdir(exist_ok=True)

    print("生成 JPEG 图片 (带 EXIF)...")
    colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
    for i, dt in enumerate(dates[:3]):
        filename = f'photo_{i+1:03d}.jpg'
        filepath = base_dir / filename
        create_jpeg_with_exif(str(filepath), dt)
        set_file_modification_time(str(filepath), dt)
        print(f"  创建: {filepath} (EXIF: {dt.strftime('%Y-%m-%d %H:%M:%S')})")

    for i, dt in enumerate(dates[3:5]):
        filename = f'trip_{i+1:03d}.jpeg'
        filepath = subdir / filename
        create_jpeg_with_exif(str(filepath), dt)
        set_file_modification_time(str(filepath), dt)
        print(f"  创建: {filepath} (EXIF: {dt.strftime('%Y-%m-%d %H:%M:%S')})")

    print("生成 PNG 图片 (无 EXIF，使用文件修改时间)...")
    png_dates = [
        datetime(2024, 1, 15, 11, 0, 0),
        datetime(2024, 2, 20, 10, 30, 0),
        datetime(2024, 3, 10, 15, 45, 0),
    ]
    for i, dt in enumerate(png_dates):
        filename = f'screenshot_{i+1:03d}.png'
        filepath = base_dir / filename
        create_minimal_png(str(filepath), color=(128, 128, 255))
        set_file_modification_time(str(filepath), dt)
        print(f"  创建: {filepath} (mtime: {dt.strftime('%Y-%m-%d %H:%M:%S')})")

    print("\n生成用于测试重名冲突的文件...")
    conflict_dir = base_dir / 'conflict_test'
    conflict_dir.mkdir(exist_ok=True)

    dt_conflict = datetime(2024, 4, 1, 12, 0, 0)
    for i in range(3):
        filename = f'conflict_img_{i+1}.jpg'
        filepath = conflict_dir / filename
        create_jpeg_with_exif(str(filepath), dt_conflict)
        set_file_modification_time(str(filepath), dt_conflict)
        print(f"  创建: {filepath} (相同 EXIF 时间)")

    print(f"\n示例图片已生成到: {base_dir.absolute()}")
    total = len(list(base_dir.rglob('*.[jJ][pP][gG]'))) + \
            len(list(base_dir.rglob('*.[jJ][pP][eE][gG]'))) + \
            len(list(base_dir.rglob('*.[pP][nN][gG]')))
    print(f"共生成 {total} 个图片文件")


if __name__ == '__main__':
    import sys
    output_dir = sys.argv[1] if len(sys.argv) > 1 else 'sample_photos'
    generate_sample_photos(output_dir)
