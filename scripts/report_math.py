"""Render the report's displayed equations as high-resolution assets (no data/model access)."""
import argparse
import json
import os
import re
from pathlib import Path
from gamerel.jsonio import write_json

ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'outputs/matplotlib-cache'))
import matplotlib
matplotlib.use('Agg')
from matplotlib.font_manager import FontProperties
from matplotlib.mathtext import math_to_image


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args();args.output_dir.mkdir(parents=True,exist_ok=True)
    text=args.source.read_text(encoding='utf-8');manifest=[]
    matplotlib.rcParams['mathtext.fontset']='stix'
    for index,block in enumerate(re.findall(r'\\\[(.*?)\\\]',text,flags=re.S)):
        block=block.replace('\\begin{aligned}','').replace('\\end{aligned}','').replace('&','').replace('\\tfrac12','\\frac{1}{2}').replace('\\tfrac','\\frac')
        pieces=re.split(r'\\\\|\\qquad|\\quad\s+(?=f_)',block)
        assets=[]
        for number,piece in enumerate(pieces):
            equation=' '.join(piece.split()).strip(', .')
            if not equation:continue
            name=f'equation_{index}_{number}.png'
            math_to_image('$'+equation+'$',str(args.output_dir/name),prop=FontProperties(family='serif',size=11),dpi=240,format='png')
            assets.append(name)
        manifest.append(assets)
    write_json(args.output_dir/'math_manifest.json', manifest)
    print(f'Rendered {sum(map(len,manifest))} equation lines from {len(manifest)} blocks')
