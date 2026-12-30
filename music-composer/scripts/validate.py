"""Check an arrangement without rendering it. Prints JSON and exits 1 when invalid."""
import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from music21.exceptions21 import Music21Exception

import musicianship
import schema
from export import arrange


def report(source):
    try:
        data = json.loads(source)
    except json.JSONDecodeError as error:
        return dict(valid=False, stage='json', errors=[dict(path='$', message=str(error))])
    errors = schema.check(data)
    if errors:
        return dict(valid=False, stage='schema', errors=errors)
    try:
        lanes = musicianship.validate(data)
    except (ValueError, Music21Exception) as error:
        return dict(valid=False, stage='music', errors=[dict(path='$', message=str(error))])
    try:
        with TemporaryDirectory() as folder:
            arrange(data, Path(folder))
    except (ValueError, Music21Exception) as error:
        return dict(valid=False, stage='export', errors=[dict(path='$', message=str(error))])
    return dict(valid=True, errors=[], lanes=lanes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Arrangement JSON path')
    result = report(parser.parse_args().source.read_text(encoding='utf-8-sig'))
    print(json.dumps(result, indent=2))
    sys.exit(not result['valid'])
