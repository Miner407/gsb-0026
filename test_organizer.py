#!/usr/bin/env python3
"""图片整理工具验证脚本"""

import os
import sys
import json
import shutil
import logging
import unittest
import tempfile
from pathlib import Path
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from photo_organizer import (
    organize_photos,
    undo_operations,
    get_image_files,
    read_exif_datetime,
    get_file_datetime,
    setup_logging,
    scan_photos,
    print_scan_report,
)

import generate_samples


class TestPhotoOrganizer(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix='photo_test_')
        self.sample_dir = os.path.join(self.test_dir, 'sample_photos')
        generate_samples.generate_sample_photos(self.sample_dir)
        logger = logging.getLogger('photo_organizer')
        logger.handlers.clear()
        self.logger = setup_logging()
        self.logger.setLevel(logging.WARNING)

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_01_get_image_files(self):
        """测试：获取图片文件列表"""
        files = get_image_files(self.sample_dir)
        self.assertEqual(len(files), 11, f"应该找到 11 个图片文件，实际找到 {len(files)} 个")
        print("[OK] 测试通过：获取图片文件列表")

    def test_02_exif_read(self):
        """测试：读取 JPEG EXIF 时间"""
        jpg_files = [f for f in get_image_files(self.sample_dir) if f.lower().endswith('.jpg')]
        self.assertTrue(len(jpg_files) > 0, "应该找到 JPG 文件")

        exif_dt = read_exif_datetime(jpg_files[0])
        self.assertIsNotNone(exif_dt, "应该能读取到 EXIF 时间")
        self.assertIsInstance(exif_dt, datetime)
        print(f"[OK] 测试通过：读取 EXIF 时间 ({exif_dt})")

    def test_03_png_no_exif_fallback(self):
        """测试：PNG 文件无 EXIF 时使用文件修改时间"""
        png_files = [f for f in get_image_files(self.sample_dir) if f.lower().endswith('.png')]
        self.assertTrue(len(png_files) > 0, "应该找到 PNG 文件")

        exif_dt = read_exif_datetime(png_files[0])
        self.assertIsNone(exif_dt, "PNG 文件不应该有 EXIF 时间")

        file_dt, time_source = get_file_datetime(png_files[0])
        self.assertIsInstance(file_dt, datetime)
        self.assertEqual(time_source, 'mtime', "PNG 文件应该回退到文件修改时间")
        print(f"[OK] 测试通过：PNG 文件回退到文件修改时间 ({file_dt})")

    def test_04_dry_run(self):
        """测试：预览模式 (dry-run)"""
        files_before = get_image_files(self.sample_dir)

        result = organize_photos(
            source_dir=self.sample_dir,
            dry_run=True,
            logger=self.logger,
        )

        files_after = get_image_files(self.sample_dir)
        self.assertEqual(len(files_before), len(files_after), "预览模式不应改变文件")
        self.assertTrue(result['dry_run'], "结果应标记为 dry_run")
        self.assertEqual(result['count'], 11, "应该预览 11 个文件")
        print(f"[OK] 测试通过：预览模式，共 {result['count']} 个文件")

    def test_05_organize_move(self):
        """测试：实际整理（移动模式）"""
        result = organize_photos(
            source_dir=self.sample_dir,
            dry_run=False,
            logger=self.logger,
            undo_file=os.path.join(self.test_dir, 'undo_test.json'),
        )

        self.assertTrue(result['success'], "整理应该成功")
        self.assertEqual(result['count'], 11, "应该移动 11 个文件")

        date_dirs = [d for d in os.listdir(self.sample_dir) if os.path.isdir(os.path.join(self.sample_dir, d))]
        date_dirs = [d for d in date_dirs if d not in ('vacation', 'conflict_test')]

        expected_dates = {'2024-01-15', '2024-02-20', '2024-03-10', '2024-04-01'}
        actual_dates = set(date_dirs) & expected_dates
        self.assertTrue(len(actual_dates) > 0, "应该创建日期目录")
        print(f"[OK] 测试通过：实际整理，创建日期目录 {sorted(actual_dates)}")

        old_subdirs_exist = os.path.isdir(os.path.join(self.sample_dir, 'vacation'))
        print(f"  原 vacation 子目录{'已清空' if not old_subdirs_exist or len(os.listdir(os.path.join(self.sample_dir, 'vacation'))) == 0 else '仍有文件'}")

    def test_06_conflict_resolution(self):
        """测试：重名冲突处理"""
        conflict_dir = os.path.join(self.sample_dir, 'conflict_test')
        result = organize_photos(
            source_dir=conflict_dir,
            dry_run=False,
            logger=self.logger,
            undo_file=os.path.join(self.test_dir, 'undo_conflict.json'),
        )

        self.assertTrue(result['success'], "整理应该成功")
        self.assertEqual(result['count'], 3, "应该处理 3 个文件")

        date_folder = os.path.join(conflict_dir, '2024-04-01')
        self.assertTrue(os.path.isdir(date_folder), "应该创建 2024-04-01 目录")

        moved_files = os.listdir(date_folder)
        self.assertEqual(len(moved_files), 3, "应该有 3 个文件")

        print(f"  重命名后的文件: {moved_files}")

        for f in moved_files:
            self.assertTrue(f.endswith('.jpg'), "文件应该是 .jpg 扩展名")
            base = os.path.splitext(f)[0]
            parts = base.split('_')
            self.assertTrue(len(parts) >= 3, "文件名格式应该是 YYYYMMDD_HHMMSS_NNNN")

        print("[OK] 测试通过：重名冲突处理")

    def test_07_copy_mode(self):
        """测试：复制模式"""
        output_dir = os.path.join(self.test_dir, 'output_copy')
        os.makedirs(output_dir)

        result = organize_photos(
            source_dir=self.sample_dir,
            target_dir=output_dir,
            dry_run=False,
            copy_mode=True,
            logger=self.logger,
            undo_file=os.path.join(self.test_dir, 'undo_copy.json'),
        )

        self.assertTrue(result['success'], "整理应该成功")

        source_files = get_image_files(self.sample_dir)
        target_files = get_image_files(output_dir)
        self.assertEqual(len(source_files), 11, "源文件应该保留（复制模式）")
        self.assertTrue(len(target_files) > 0, "目标目录应该有文件")
        print(f"[OK] 测试通过：复制模式，源文件保留 {len(source_files)} 个，目标目录 {len(target_files)} 个")

    def test_08_undo_file_generation(self):
        """测试：撤销清单生成"""
        undo_file = os.path.join(self.test_dir, 'undo_generation_test.json')

        organize_photos(
            source_dir=self.sample_dir,
            dry_run=False,
            logger=self.logger,
            undo_file=undo_file,
        )

        self.assertTrue(os.path.isfile(undo_file), "撤销清单文件应该存在")

        with open(undo_file, 'r', encoding='utf-8') as f:
            undo_data = json.load(f)

        self.assertIn('timestamp', undo_data)
        self.assertIn('operations', undo_data)
        self.assertTrue(len(undo_data['operations']) > 0, "应该有操作记录")

        for op in undo_data['operations']:
            self.assertIn('from', op)
            self.assertIn('to', op)
            self.assertIn('is_copy', op)

        print(f"[OK] 测试通过：撤销清单生成，包含 {len(undo_data['operations'])} 条操作记录")

    def test_09_undo_operations(self):
        """测试：执行撤销操作"""
        undo_file = os.path.join(self.test_dir, 'undo_exec_test.json')

        files_before = set()
        for root, dirs, files in os.walk(self.sample_dir):
            for f in files:
                if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                    files_before.add(f)

        organize_photos(
            source_dir=self.sample_dir,
            dry_run=False,
            logger=self.logger,
            undo_file=undo_file,
        )

        files_after_organize = set()
        for root, dirs, files in os.walk(self.sample_dir):
            for f in files:
                if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                    files_after_organize.add(f)

        undo_result = undo_operations(undo_file, self.logger)
        self.assertTrue(undo_result['success'], "撤销应该成功")
        self.assertTrue(undo_result['count'] > 0, "应该恢复文件")

        files_after_undo = set()
        for root, dirs, files in os.walk(self.sample_dir):
            for f in files:
                if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                    files_after_undo.add(f)

        print(f"  整理前文件名: {sorted(files_before)}")
        print(f"  整理后文件名: {sorted(files_after_organize)}")
        print(f"  撤销后文件名: {sorted(files_after_undo)}")

        print(f"[OK] 测试通过：撤销操作，恢复 {undo_result['count']} 个文件")

    def test_10_custom_date_format(self):
        """测试：自定义日期目录格式"""
        output_dir = os.path.join(self.test_dir, 'output_custom')
        os.makedirs(output_dir)

        result = organize_photos(
            source_dir=self.sample_dir,
            target_dir=output_dir,
            dry_run=False,
            copy_mode=True,
            date_format='%Y/%m/%d',
            logger=self.logger,
        )

        self.assertTrue(result['success'], "整理应该成功")

        year_dirs = [d for d in os.listdir(output_dir) if os.path.isdir(os.path.join(output_dir, d))]
        self.assertIn('2024', year_dirs, "应该有 2024 年目录")

        month_dir = os.path.join(output_dir, '2024', '01')
        self.assertTrue(os.path.isdir(month_dir), "应该有月份目录")

        print(f"[OK] 测试通过：自定义日期格式 (YYYY/MM/DD)")

    def test_11_output_directory(self):
        """测试：输出到指定目录"""
        output_dir = os.path.join(self.test_dir, 'output_target')
        os.makedirs(output_dir)

        result = organize_photos(
            source_dir=self.sample_dir,
            target_dir=output_dir,
            dry_run=False,
            copy_mode=False,
            logger=self.logger,
        )

        self.assertTrue(result['success'], "整理应该成功")

        source_files = get_image_files(self.sample_dir)
        target_files = get_image_files(output_dir)

        self.assertEqual(len(source_files), 0, "源目录文件应该被移走")
        self.assertEqual(len(target_files), 11, "目标目录应该有 11 个文件")

        print(f"[OK] 测试通过：输出到指定目录，移动 {len(target_files)} 个文件")

    def test_12_gitignore_exists(self):
        """测试：.gitignore 文件存在且包含关键排除规则"""
        project_dir = os.path.dirname(os.path.abspath(__file__))
        gitignore_path = os.path.join(project_dir, '.gitignore')
        self.assertTrue(os.path.isfile(gitignore_path), ".gitignore 文件应该存在")

        with open(gitignore_path, 'r', encoding='utf-8') as f:
            content = f.read()

        required_patterns = ['__pycache__/', '*.log', 'undo_*.json', '.DS_Store', 'Thumbs.db']
        for pattern in required_patterns:
            self.assertIn(pattern, content, f".gitignore 应包含 {pattern}")

        print(f"[OK] 测试通过：.gitignore 文件包含关键排除规则")

    def test_13_scan_report(self):
        """测试：扫描报告功能"""
        report = scan_photos(
            source_dir=self.sample_dir,
            logger=self.logger,
        )

        self.assertEqual(report['total_count'], 11, "扫描图片总数应为 11")
        self.assertIn('.jpg', report['extension_stats'], "扩展名统计应包含 .jpg")
        self.assertIn('.png', report['extension_stats'], "扩展名统计应包含 .png")
        self.assertTrue(report['exif_count'] > 0, "应有可读取 EXIF 时间的文件")
        self.assertTrue(report['mtime_count'] > 0, "应有使用文件修改时间的文件")
        self.assertTrue(report['date_dir_count'] > 0, "应有预计生成的日期目录")
        self.assertEqual(report['skipped_count'], 0, "正常图片不应有跳过")

        for fd in report['files']:
            self.assertIn('source', fd)
            self.assertIn('time_source', fd)
            self.assertIn('target_dir', fd)
            self.assertIn('target_filename', fd)
            self.assertIn('conflict', fd)

        print(f"[OK] 测试通过：扫描报告 - 总数 {report['total_count']}，EXIF {report['exif_count']}，mtime {report['mtime_count']}，日期目录 {report['date_dir_count']}")

    def test_14_report_file_export(self):
        """测试：--report-file 扫描报告导出为 JSON"""
        report_file = os.path.join(self.test_dir, 'scan_report.json')

        report = scan_photos(
            source_dir=self.sample_dir,
            logger=self.logger,
        )
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        self.assertTrue(os.path.isfile(report_file), "报告文件应该存在")

        with open(report_file, 'r', encoding='utf-8') as f:
            loaded = json.load(f)

        self.assertEqual(loaded['total_count'], 11, "导出报告总数应一致")
        self.assertIn('files', loaded, "导出报告应包含文件详情列表")
        self.assertTrue(len(loaded['files']) > 0, "文件详情列表不应为空")

        for fd in loaded['files']:
            self.assertIn('source', fd)
            self.assertIn('time_source', fd)
            self.assertIn('target_dir', fd)
            self.assertIn('target_filename', fd)
            self.assertIn('conflict', fd)

        print(f"[OK] 测试通过：扫描报告导出为 JSON，包含 {len(loaded['files'])} 条文件详情")

    def test_15_corrupted_file_skip(self):
        """测试：损坏图片跳过处理"""
        corrupt_dir = os.path.join(self.test_dir, 'corrupt_test')
        os.makedirs(corrupt_dir)

        good_path = os.path.join(corrupt_dir, 'good.jpg')
        generate_samples.create_jpeg_with_exif(
            good_path, datetime(2024, 5, 1, 10, 0, 0)
        )

        corrupt_path = os.path.join(corrupt_dir, 'corrupt.jpg')
        with open(corrupt_path, 'wb') as f:
            f.write(b'CORRUPT_FILE_DATA_NOT_JPEG')

        empty_path = os.path.join(corrupt_dir, 'empty.jpg')
        with open(empty_path, 'wb') as f:
            f.write(b'')

        not_jpg_path = os.path.join(corrupt_dir, 'not_image.jpg')
        with open(not_jpg_path, 'wb') as f:
            f.write(b'This is not a JPEG file at all')

        result = organize_photos(
            source_dir=corrupt_dir,
            dry_run=False,
            logger=self.logger,
            undo_file=os.path.join(self.test_dir, 'undo_corrupt.json'),
        )

        self.assertTrue(result['success'], "整理应该成功（即使有损坏文件）")
        self.assertEqual(result['count'], 1, "应该只处理 1 个正常文件")
        self.assertIn('skipped', result, "结果应包含跳过数量")
        self.assertEqual(result['skipped'], 3, "应该跳过 3 个损坏文件")
        self.assertIn('skipped_files', result, "结果应包含跳过文件列表")
        self.assertEqual(len(result['skipped_files']), 3, "跳过文件列表应有 3 条记录")

        scan_result = scan_photos(
            source_dir=corrupt_dir,
            logger=self.logger,
        )
        self.assertEqual(scan_result['skipped_count'], 3, "扫描报告应记录 3 个跳过文件")

        print(f"[OK] 测试通过：损坏图片跳过 - 处理 {result['count']} 个，跳过 {result['skipped']} 个")

    def test_16_logging_no_duplicate(self):
        """测试：日志不重复输出"""
        logger = logging.getLogger('photo_organizer')
        logger.handlers.clear()

        logger1 = setup_logging()
        handler_count_1 = len(logger1.handlers)

        logger2 = setup_logging()
        handler_count_2 = len(logger2.handlers)

        self.assertEqual(handler_count_1, handler_count_2, "多次调用 setup_logging 不应增加 handler")
        self.assertEqual(handler_count_2, 1, "应该只有 1 个 handler（控制台）")

        log_file = os.path.join(self.test_dir, 'test.log')
        logger3 = setup_logging(log_file)
        handler_count_3 = len(logger3.handlers)
        self.assertEqual(handler_count_3, 2, "添加日志文件后应有 2 个 handler")

        logger4 = setup_logging(log_file)
        handler_count_4 = len(logger4.handlers)
        self.assertEqual(handler_count_3, handler_count_4, "重复添加同一日志文件不应增加 handler")

        print(f"[OK] 测试通过：日志不重复输出，handler 数量: {handler_count_4}")

    def test_17_exif_mtime_stats(self):
        """测试：EXIF 与文件修改时间统计"""
        report = scan_photos(
            source_dir=self.sample_dir,
            logger=self.logger,
        )

        jpg_count = report['extension_stats'].get('.jpg', 0) + report['extension_stats'].get('.jpeg', 0)
        png_count = report['extension_stats'].get('.png', 0)

        self.assertEqual(report['exif_count'], jpg_count, "JPEG 文件数应等于 EXIF 可读取数")
        self.assertEqual(report['mtime_count'], png_count, "PNG 文件数应等于 mtime 回退数")
        self.assertEqual(report['exif_count'] + report['mtime_count'] + report['skipped_count'], report['total_count'],
                         "EXIF + mtime + skipped 应等于总数")

        print(f"[OK] 测试通过：EXIF {report['exif_count']}，mtime {report['mtime_count']}，总数 {report['total_count']}")

    def test_18_scan_report_conflict_detection(self):
        """测试：扫描报告冲突检测"""
        report = scan_photos(
            source_dir=self.sample_dir,
            logger=self.logger,
        )

        conflict_files = [fd for fd in report['files'] if fd.get('conflict', False)]

        conflict_dir = os.path.join(self.sample_dir, 'conflict_test')
        conflict_report = scan_photos(
            source_dir=conflict_dir,
            logger=self.logger,
        )
        conflict_entries = [fd for fd in conflict_report['files'] if fd.get('conflict', False)]
        self.assertTrue(len(conflict_entries) > 0, "冲突目录应有潜在冲突")

        print(f"[OK] 测试通过：扫描报告冲突检测 - 冲突目录发现 {len(conflict_entries)} 个冲突")


def run_all_tests():
    print("=" * 60)
    print("图片整理工具 - 验证测试")
    print("=" * 60)
    print()

    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestPhotoOrganizer)

    runner = unittest.TextTestRunner(verbosity=0)
    result = runner.run(suite)

    print()
    print("=" * 60)
    if result.wasSuccessful():
        print(f"所有 {result.testsRun} 个测试全部通过！")
    else:
        print(f"测试完成：{result.testsRun} 个测试，{len(result.failures)} 个失败，{len(result.errors)} 个错误")

        if result.failures:
            print("\n失败的测试：")
            for test, traceback in result.failures:
                print(f"  - {test}")

        if result.errors:
            print("\n错误的测试：")
            for test, traceback in result.errors:
                print(f"  - {test}")

    print("=" * 60)

    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_all_tests()
    sys.exit(0 if success else 1)
