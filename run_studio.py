"""Stable direct launcher: python run_studio.py"""
import sys

def run():
    try:
        from main import main
    except ImportError as exc:
        print('Program başlatılamadı:',exc,'\nKurulum: py -3.10 -m pip install -r requirements.txt',file=sys.stderr)
        return 1
    return main()

if __name__=='__main__':sys.exit(run())
