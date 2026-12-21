"""Measure the sustained load delivered to the three benchmark workers."""

def worker_cores(start, end):
    elapsed = end['load_monotonic_s'] - start['load_monotonic_s']
    a, b = start['worker_cpu_s'], end['worker_cpu_s']
    assert elapsed > 0 and len(a) == len(b) == 3
    assert all(y >= x for x, y in zip(a, b))
    return sum(y - x for x, y in zip(a, b)) / elapsed


def delivered_load(protocol, attempt, samples):
    intervals = [
        worker_cores(a, b) for a, b in zip(samples, samples[1:])
        if b['load_monotonic_s'] - a['load_monotonic_s'] >= protocol['interval_evaluation_min_s']
    ]
    assert intervals
    values = dict(warmup=worker_cores(protocol['before_warmup'], protocol['after_warmup']),
                  boot=worker_cores(attempt['load_before_boot'], attempt['load_after_boot']),
                  launch=worker_cores(samples[0], samples[-1]), lowest_interval=min(intervals))
    minimum = min(values.values())
    return dict(**values, minimum=minimum, verified=minimum >= protocol['minimum_interval_cpu_cores'])
