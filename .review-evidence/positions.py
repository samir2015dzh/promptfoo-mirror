metrics=('Lines','Statements','Branches','Functions')

def coordinates(location):
    return tuple(location[span].get(field) for span in ['start', 'end'] for field in ['line', 'column'])


def hits(report):
    tracks = {metric: {} for metric in metrics}
    def add(metric, path, position, count):
        track = tracks[metric]
        key = (path, position)
        if metric != 'Lines' and key in track:
            suffix = 2
            while (path, position, suffix) in track:
                suffix += 1
            key = (path, position, suffix)
        track[key] = track.get(key, False) or count > 0

    for path, data in report.items():
        for idx, loc in data['statementMap'].items():
            count = data['s'][idx]
            add('Statements', path, coordinates(loc), count)
            add('Lines', path, loc['start']['line'], count)
        for idx, function in data['fnMap'].items():
            add('Functions', path, coordinates(function['loc']), data['f'][idx])
        for idx, branch in data['branchMap'].items():
            for arm, count in enumerate(data['b'][idx]):
                key = (coordinates(branch['loc']), branch['type'], arm)
                add('Branches', path, key, count)
    return tracks


