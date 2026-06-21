#!/usr/bin/env python3
"""本地图片 EXIF 整理与重命名工具"""

import os
import sys
import argparse
import shutil
import struct
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, List, Dict

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.JPG', '.JPEG', '.PNG'}


def setup_logging(log_file: Optional[str] = None) -> logging.Logger:
    logger = logging.getLogger('photo_organizer')

    if not logger.handlers:
        logger.setLevel(logging.INFO)
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    if log_file:
        file_handler_exists = any(
            isinstance(h, logging.FileHandler) and getattr(h, 'baseFilename', None) == os.path.abspath(log_file)
            for h in logger.handlers
        )
        if not file_handler_exists:
            formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

    return logger


def is_valid_jpeg(filepath: str) -> bool:
    try:
        with open(filepath, 'rb') as f:
            header = f.read(2)
        return len(header) >= 2 and header == b'\xff\xd8'
    except (IOError, OSError):
        return False


def read_exif_datetime(filepath: str) -> Optional[datetime]:
    ext = os.path.splitext(filepath)[1].lower()
    if ext in ('.jpg', '.jpeg'):
        return _read_jpeg_exif(filepath)
    return None


def _read_jpeg_exif(filepath: str) -> Optional[datetime]:
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
    except (IOError, OSError):
        return None

    if len(data) < 2 or data[:2] != b'\xff\xd8':
        return None

    offset = 2
    while offset < len(data):
        if offset + 2 > len(data):
            break
        marker = data[offset:offset + 2]
        if marker[0] != 0xff:
            break
        if offset + 4 > len(data):
            break
        segment_length = struct.unpack('>H', data[offset + 2:offset + 4])[0]

        if marker == b'\xff\xe1':
            if offset + 4 + 6 > len(data):
                break
            exif_header = data[offset + 4:offset + 4 + 6]
            if exif_header[:4] == b'Exif':
                tiff_offset = offset + 4 + 6
                return _parse_tiff_datetime(data, tiff_offset)
            break

        offset += 2 + segment_length

    return None


def _parse_tiff_datetime(data: bytes, tiff_offset: int) -> Optional[datetime]:
    if tiff_offset + 8 > len(data):
        return None

    byte_order = data[tiff_offset:tiff_offset + 2]
    if byte_order == b'II':
        endian = '<'
    elif byte_order == b'MM':
        endian = '>'
    else:
        return None

    magic = struct.unpack(endian + 'H', data[tiff_offset + 2:tiff_offset + 4])[0]
    if magic != 42:
        return None

    ifd_offset = struct.unpack(endian + 'I', data[tiff_offset + 4:tiff_offset + 8])[0]
    ifd_abs = tiff_offset + ifd_offset

    if ifd_abs + 2 > len(data):
        return None

    num_entries = struct.unpack(endian + 'H', data[ifd_abs:ifd_abs + 2])[0]
    entry_offset = ifd_abs + 2

    datetime_str = None
    datetime_original_str = None

    for i in range(num_entries):
        entry_start = entry_offset + i * 12
        if entry_start + 12 > len(data):
            break

        tag = struct.unpack(endian + 'H', data[entry_start:entry_start + 2])[0]
        tag_type = struct.unpack(endian + 'H', data[entry_start + 2:entry_start + 4])[0]
        count = struct.unpack(endian + 'I', data[entry_start + 4:entry_start + 8])[0]
        value_offset = data[entry_start + 8:entry_start + 12]

        if tag_type == 2 and count <= 4:
            val_str = value_offset[:count].decode('ascii', errors='ignore').rstrip('\x00')
        else:
            offset_val = struct.unpack(endian + 'I', value_offset)[0]
            abs_offset = tiff_offset + offset_val
            if abs_offset + count > len(data):
                continue
            val_str = data[abs_offset:abs_offset + count].decode('ascii', errors='ignore').rstrip('\x00')

        if tag == 0x0132:
            datetime_str = val_str
        elif tag == 0x9003:
            datetime_original_str = val_str

    dt_str = datetime_original_str or datetime_str
    if dt_str:
        try:
            return datetime.strptime(dt_str, '%Y:%m:%d %H:%M:%S')
        except ValueError:
            pass

    return None


def get_file_datetime(filepath: str) -> Tuple[Optional[datetime], str]:
    ext = os.path.splitext(filepath)[1].lower()

    if ext in ('.jpg', '.jpeg'):
        if not is_valid_jpeg(filepath):
            return None, 'corrupt'
        exif_dt = read_exif_datetime(filepath)
        if exif_dt:
            return exif_dt, 'exif'
        try:
            mtime = os.path.getmtime(filepath)
            return datetime.fromtimestamp(mtime), 'mtime'
        except OSError:
            return None, 'error'

    exif_dt = read_exif_datetime(filepath)
    if exif_dt:
        return exif_dt, 'exif'

    try:
        mtime = os.path.getmtime(filepath)
        return datetime.fromtimestamp(mtime), 'mtime'
    except OSError:
        return None, 'error'


def get_image_files(directory: str) -> List[str]:
    image_files = []
    for root, dirs, files in os.walk(directory):
        for file in files:
            ext = os.path.splitext(file)[1]
            if ext in IMAGE_EXTENSIONS:
                image_files.append(os.path.join(root, file))
    return sorted(image_files)


def generate_new_name(dt: datetime, index: int, ext: str) -> str:
    date_str = dt.strftime('%Y%m%d')
    time_str = dt.strftime('%H%M%S')
    return f"{date_str}_{time_str}_{index:04d}{ext.lower()}"


def get_date_dir(dt: datetime, date_format: str = '%Y-%m-%d') -> str:
    return dt.strftime(date_format)


def resolve_conflict(target_dir: str, base_name: str, ext: str) -> str:
    candidate = base_name + ext
    counter = 1
    while os.path.exists(os.path.join(target_dir, candidate)):
        candidate = f"{base_name}_{counter}{ext}"
        counter += 1
    return candidate


def scan_photos(
    source_dir: str,
    target_dir: Optional[str] = None,
    date_format: str = '%Y-%m-%d',
    logger: Optional[logging.Logger] = None,
) -> Dict:
    if logger is None:
        logger = setup_logging()

    source_dir = os.path.abspath(source_dir)
    if target_dir is None:
        target_dir = source_dir
    else:
        target_dir = os.path.abspath(target_dir)

    image_files = get_image_files(source_dir)

    total_count = len(image_files)
    ext_stats: Dict[str, int] = {}
    exif_count = 0
    mtime_count = 0
    skipped_count = 0
    skipped_files: List[Dict] = []
    date_dirs: Dict[str, int] = {}
    name_tracker: Dict[str, int] = {}
    potential_conflicts = 0
    file_details: List[Dict] = []

    for filepath in image_files:
        ext = os.path.splitext(filepath)[1].lower()
        ext_stats[ext] = ext_stats.get(ext, 0) + 1

        try:
            dt, time_source = get_file_datetime(filepath)
        except Exception as e:
            skipped_count += 1
            skipped_files.append({
                'source': filepath,
                'reason': f"无法读取文件时间: {e}",
            })
            file_details.append({
                'source': filepath,
                'time_source': 'error',
                'target_dir': '',
                'target_filename': '',
                'conflict': False,
            })
            if logger:
                logger.warning(f"跳过文件 (无法读取时间): {filepath} - {e}")
            continue

        if dt is None:
            skipped_count += 1
            skipped_files.append({
                'source': filepath,
                'reason': '无法获取有效时间',
            })
            file_details.append({
                'source': filepath,
                'time_source': 'error',
                'target_dir': '',
                'target_filename': '',
                'conflict': False,
            })
            if logger:
                logger.warning(f"跳过文件 (无有效时间): {filepath}")
            continue

        if time_source == 'exif':
            exif_count += 1
        else:
            mtime_count += 1

        date_dir_name = get_date_dir(dt, date_format)
        date_dirs[date_dir_name] = date_dirs.get(date_dir_name, 0) + 1

        target_date_dir = os.path.join(target_dir, date_dir_name)
        base_name = f"{dt.strftime('%Y%m%d_%H%M%S')}"
        new_filename = f"{base_name}{ext.lower()}"

        name_key = os.path.join(date_dir_name, new_filename)
        name_tracker[name_key] = name_tracker.get(name_key, 0) + 1

        has_conflict = name_tracker[name_key] > 1
        if has_conflict:
            potential_conflicts += 1

        if name_tracker[name_key] > 1:
            conflict_suffix = f"_{name_tracker[name_key] - 1}"
            final_filename = f"{base_name}{conflict_suffix}{ext.lower()}"
        else:
            final_filename = new_filename

        file_details.append({
            'source': filepath,
            'time_source': time_source,
            'target_dir': date_dir_name,
            'target_filename': final_filename,
            'conflict': has_conflict,
        })

    report = {
        'total_count': total_count,
        'extension_stats': ext_stats,
        'exif_count': exif_count,
        'mtime_count': mtime_count,
        'skipped_count': skipped_count,
        'skipped_files': skipped_files,
        'date_dir_count': len(date_dirs),
        'date_dirs': date_dirs,
        'potential_conflicts': potential_conflicts,
        'files': file_details,
    }

    return report


def print_scan_report(report: Dict, logger: Optional[logging.Logger] = None):
    if logger is None:
        logger = setup_logging()

    logger.info("=" * 50)
    logger.info("扫描报告")
    logger.info("=" * 50)
    logger.info(f"图片总数: {report['total_count']}")
    logger.info(f"按扩展名统计: {json.dumps(report['extension_stats'], ensure_ascii=False)}")
    logger.info(f"EXIF 时间可读取: {report['exif_count']}")
    logger.info(f"文件修改时间回退: {report['mtime_count']}")
    logger.info(f"跳过文件数: {report['skipped_count']}")
    logger.info(f"预计日期目录数: {report['date_dir_count']}")
    logger.info(f"潜在重名冲突: {report['potential_conflicts']}")

    if report['skipped_files']:
        logger.info("跳过的文件:")
        for sf in report['skipped_files']:
            logger.info(f"  - {sf['source']}: {sf['reason']}")

    logger.info("=" * 50)


def organize_photos(
    source_dir: str,
    target_dir: Optional[str] = None,
    dry_run: bool = False,
    copy_mode: bool = False,
    date_format: str = '%Y-%m-%d',
    logger: Optional[logging.Logger] = None,
    undo_file: Optional[str] = None,
) -> Dict:
    if logger is None:
        logger = setup_logging()

    source_dir = os.path.abspath(source_dir)
    if target_dir is None:
        target_dir = source_dir
    else:
        target_dir = os.path.abspath(target_dir)

    if not os.path.isdir(source_dir):
        logger.error(f"源目录不存在: {source_dir}")
        return {'success': False, 'error': '源目录不存在'}

    image_files = get_image_files(source_dir)
    if not image_files:
        logger.warning("未找到图片文件")
        return {'success': True, 'moved': [], 'count': 0, 'skipped': 0}

    logger.info(f"找到 {len(image_files)} 个图片文件")

    date_groups: Dict[str, List[Tuple[str, datetime]]] = {}
    skipped_count = 0
    skipped_files: List[Dict] = []

    for filepath in image_files:
        try:
            dt, time_source = get_file_datetime(filepath)
            if dt is None:
                skipped_count += 1
                skipped_files.append({
                    'source': filepath,
                    'reason': '无法获取有效时间',
                })
                logger.warning(f"跳过文件 (无有效时间): {filepath}")
                continue
        except Exception as e:
            skipped_count += 1
            skipped_files.append({
                'source': filepath,
                'reason': str(e),
            })
            logger.warning(f"跳过文件 (异常): {filepath} - {e}")
            continue

        date_dir = get_date_dir(dt, date_format)
        if date_dir not in date_groups:
            date_groups[date_dir] = []
        date_groups[date_dir].append((filepath, dt))

    moved_files = []
    undo_entries = []

    for date_dir, files in sorted(date_groups.items()):
        target_date_dir = os.path.join(target_dir, date_dir)

        if not dry_run:
            os.makedirs(target_date_dir, exist_ok=True)

        sorted_files = sorted(files, key=lambda x: x[1])

        for idx, (filepath, dt) in enumerate(sorted_files, start=1):
            ext = os.path.splitext(filepath)[1]
            base_name = f"{dt.strftime('%Y%m%d_%H%M%S')}_{idx:04d}"

            try:
                if date_dir == os.path.basename(os.path.dirname(filepath)):
                    new_filename = resolve_conflict(os.path.dirname(filepath), base_name, ext.lower())
                else:
                    new_filename = resolve_conflict(target_date_dir, base_name, ext.lower())
            except Exception as e:
                skipped_count += 1
                skipped_files.append({
                    'source': filepath,
                    'reason': f"冲突解析失败: {e}",
                })
                logger.warning(f"跳过文件 (冲突解析失败): {filepath} - {e}")
                continue

            new_filepath = os.path.join(target_date_dir, new_filename)

            if filepath == new_filepath:
                logger.info(f"跳过 (已就位): {filepath}")
                continue

            logger.info(f"{'预览: ' if dry_run else ''}{filepath} -> {new_filepath}")

            moved_files.append({
                'source': filepath,
                'target': new_filepath,
                'date': date_dir,
                'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
            })

            undo_entries.append({
                'from': new_filepath,
                'to': filepath,
                'is_copy': copy_mode,
            })

            if not dry_run:
                try:
                    if copy_mode:
                        shutil.copy2(filepath, new_filepath)
                    else:
                        shutil.move(filepath, new_filepath)
                except Exception as e:
                    logger.error(f"操作失败 {filepath}: {e}")
                    moved_files.pop()
                    undo_entries.pop()

    if undo_file and not dry_run and undo_entries:
        undo_data = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'source_dir': source_dir,
            'target_dir': target_dir,
            'operations': undo_entries,
        }
        with open(undo_file, 'w', encoding='utf-8') as f:
            json.dump(undo_data, f, ensure_ascii=False, indent=2)
        logger.info(f"撤销清单已保存到: {undo_file}")

    result = {
        'success': True,
        'moved': moved_files,
        'count': len(moved_files),
        'skipped': skipped_count,
        'skipped_files': skipped_files,
        'dry_run': dry_run,
    }

    logger.info(f"{'预览: ' if dry_run else ''}共处理 {len(moved_files)} 个文件，跳过 {skipped_count} 个文件")

    return result


def undo_operations(undo_file: str, logger: Optional[logging.Logger] = None) -> Dict:
    if logger is None:
        logger = setup_logging()

    if not os.path.isfile(undo_file):
        logger.error(f"撤销清单不存在: {undo_file}")
        return {'success': False, 'error': '撤销清单不存在'}

    with open(undo_file, 'r', encoding='utf-8') as f:
        undo_data = json.load(f)

    operations = undo_data.get('operations', [])
    restored = []
    errors = []

    for op in reversed(operations):
        from_path = op['from']
        to_path = op['to']
        is_copy = op.get('is_copy', False)

        if not os.path.exists(from_path):
            logger.warning(f"源文件不存在，跳过: {from_path}")
            errors.append(f"源文件不存在: {from_path}")
            continue

        to_dir = os.path.dirname(to_path)
        os.makedirs(to_dir, exist_ok=True)

        base, ext = os.path.splitext(os.path.basename(to_path))
        final_to_path = os.path.join(to_dir, resolve_conflict(to_dir, base, ext))

        try:
            if is_copy:
                os.remove(from_path)
                logger.info(f"删除复制文件: {from_path}")
            else:
                shutil.move(from_path, final_to_path)
                logger.info(f"撤销: {from_path} -> {final_to_path}")
            restored.append({'from': from_path, 'to': final_to_path})
        except Exception as e:
            logger.error(f"撤销失败 {from_path}: {e}")
            errors.append(f"{from_path}: {e}")

    result = {
        'success': len(errors) == 0,
        'restored': restored,
        'count': len(restored),
        'errors': errors,
    }

    logger.info(f"撤销完成，恢复 {len(restored)} 个文件，{len(errors)} 个错误")

    return result


def main():
    parser = argparse.ArgumentParser(
        description='本地图片 EXIF 整理与重命名工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s ./photos                      # 整理当前目录下的 photos 文件夹
  %(prog)s ./photos --dry-run            # 预览整理效果
  %(prog)s ./photos -o ./organized       # 整理到指定输出目录
  %(prog)s ./photos --copy               # 复制模式（不移动原文件）
  %(prog)s ./photos --report-file report.json  # 导出扫描报告
  %(prog)s --undo undo_20240101.json     # 执行撤销操作
        """
    )

    parser.add_argument('source', nargs='?', help='源图片目录')
    parser.add_argument('-o', '--output', help='输出目录（默认与源目录相同）')
    parser.add_argument('--dry-run', action='store_true', help='预览模式，不实际移动文件')
    parser.add_argument('--copy', action='store_true', help='复制模式（保留原文件）')
    parser.add_argument('--date-format', default='%Y-%m-%d', help='日期目录格式（默认: %%Y-%%m-%%d）')
    parser.add_argument('--undo', help='从指定的撤销清单文件执行撤销操作')
    parser.add_argument('--log-file', help='日志文件路径')
    parser.add_argument('--undo-file', help='自定义撤销清单输出路径')
    parser.add_argument('--report-file', help='扫描报告导出为 JSON 文件')

    args = parser.parse_args()

    if args.undo:
        logger = setup_logging(args.log_file)
        result = undo_operations(args.undo, logger)
        sys.exit(0 if result['success'] else 1)

    if not args.source:
        parser.print_help()
        sys.exit(1)

    logger = setup_logging(args.log_file)

    if args.dry_run:
        logger.info("=== 预览模式 (dry-run) ===")

    if args.report_file:
        logger.info("正在扫描图片...")
        report = scan_photos(
            source_dir=args.source,
            target_dir=args.output,
            date_format=args.date_format,
            logger=logger,
        )
        print_scan_report(report, logger)
        with open(args.report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        logger.info(f"扫描报告已导出到: {args.report_file}")

    undo_file = args.undo_file
    if not undo_file and not args.dry_run:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        undo_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), f'undo_{timestamp}.json')

    result = organize_photos(
        source_dir=args.source,
        target_dir=args.output,
        dry_run=args.dry_run,
        copy_mode=args.copy,
        date_format=args.date_format,
        logger=logger,
        undo_file=undo_file,
    )

    sys.exit(0 if result['success'] else 1)


if __name__ == '__main__':
    main()
