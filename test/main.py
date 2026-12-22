import unittest
import argparse
import sys
from importlib import import_module
from pathlib import Path

MODULES = ['douyin', 'bilibili', 'jd', 'kuaishou', 'taobao', 'weibo', 'xhs', 'test_proxys_io']

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    parser = argparse.ArgumentParser(description='Test program.')
    parser.add_argument('-m', '--modules', type=str, help='Modules to test like douyin, detault value to test all modules', default='')
    args = parser.parse_args()

    if args.modules:
        modules = args.modules.split(' ')
    else:
        modules = MODULES

    suite = unittest.TestSuite()
    for module in modules:
        m = import_module(module)
        suite.addTest(unittest.TestLoader().loadTestsFromTestCase(getattr(m, 'TestModule')))

    # 运行测试
    runner = unittest.TextTestRunner()
    runner.run(suite)
