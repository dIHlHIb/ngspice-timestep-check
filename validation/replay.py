"""Replay one of the 240 original-settings tests with the distributed script."""
import argparse, json, sys
from pathlib import Path
folder = Path(__file__).resolve().parent
sys.path.insert(0,str(folder.parent))
import stepcheck as sc

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('circuit',type=int,choices=range(1,31))
    p.add_argument('setting',type=int,choices=range(8))
    p.add_argument('--limit',help='override the test limit')
    args = p.parse_args()
    spec = json.loads((folder/'decks/cases.json').read_text())[args.circuit-1]
    key, denominator, opts = json.loads((folder/'settings.json').read_text())[args.setting]
    d = sc.Deck(folder/'decks'/(spec['key']+'.cir'))
    d.opts.update(opts)
    d.cap = d.stop/denominator
    d.original = f'{d.step:.17g} {d.stop:.17g} 0 {d.cap:.17g}'
    query = sc.measurement(spec['measure'])
    limit = sc.number(args.limit) if args.limit else (1e-5*d.stop if len(query)==2 else 1e-4)
    print(spec['key'], key, spec['measure'])
    print(json.dumps(sc.check(d,query,limit=limit,half=True),indent=2))

if __name__ == '__main__':
    main()
