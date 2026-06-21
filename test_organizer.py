#!/usr/bin/env python3
"""图片整理工具验证脚本"""

import os
import sys
import json
import shutil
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
)

import generate_samples


class TestPhotoOrganizer(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix='photo_test_')
        self.sample_dir = os.path.join(self.test_dir, 'sample_photos')
        generate_samples.generate_sample_photos(self.sample_dir)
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

        file_dt = get_file_datetime(png_files[0])
        self.assertIsInstance(file_dt, datetime)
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

        has_conflict_suffix = any('_' in f and not f.startswith('photo_') for f in moved_files)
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
    import logging
    success = run_all_tests()
    sys.exit(0 if success else 1)
