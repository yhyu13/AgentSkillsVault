from config import load_config
from report import build_report

def main():
    settings = load_config("demo")
    return build_report(settings)

if __name__ == "__main__":
    print(main())
