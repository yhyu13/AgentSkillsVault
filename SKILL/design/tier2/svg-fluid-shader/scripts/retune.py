import argparse
from pathlib import Path
import re
from xml.etree import ElementTree as xml


NS = 'http://www.w3.org/2000/svg'
ASSET = Path(__file__).resolve().parents[1] / 'assets' / 'jade-fluid.svg'


def clamp(value):
    return max(0.0, min(1.0, value))


def pulse_table(bands, broad):
    values = []
    for index in range(257):
        height = index / 256
        wave = height * bands + 0.11
        distance = abs(wave - round(wave))
        envelope = clamp((height - 0.17) * 8) * clamp((0.90 - height) * 8)
        edge, ramp, opacity = (0.28, 0.20, 0.68) if broad else (0.18, 0.12, 0.97)
        alpha = opacity * envelope * clamp((edge - distance) / ramp)
        values.append(format(round(alpha, 3), 'g'))
    return ' '.join(values)


def make_variant(bands, gold):
    xml.register_namespace('', NS)
    root = xml.parse(ASSET).getroot()
    for result, broad in (('ridges', False), ('shadowRidges', True)):
        selector = f'.//{{{NS}}}feComponentTransfer[@result="{result}"]/{{{NS}}}feFuncA'
        root.find(selector).set('tableValues', pulse_table(bands, broad))
    root.find(f'.//{{{NS}}}feFlood[@result="gold"]').set('flood-color', gold)
    return root


def main():
    cli = argparse.ArgumentParser(description='Retune the gold contours in the bundled native SVG.')
    cli.add_argument('--bands', type=int, default=12)
    cli.add_argument('--gold', default='#f7c775')
    cli.add_argument('--output', type=Path, required=True)
    args = cli.parse_args()
    if not 3 <= args.bands <= 18:
        cli.error('--bands must be between 3 and 18')
    if not re.fullmatch(r'#[0-9a-fA-F]{6}', args.gold):
        cli.error('--gold must be a 6-digit hex color')
    if args.output.suffix.lower() != '.svg':
        cli.error('--output must end in .svg')
    try:
        root = make_variant(args.bands, args.gold)
        with args.output.open('xb') as out:
            xml.ElementTree(root).write(out, encoding='utf-8', xml_declaration=True)
    except OSError as error:
        cli.error(str(error))
    print(f'{args.output}: {args.bands} contour periods')


if __name__ == '__main__':
    main()
