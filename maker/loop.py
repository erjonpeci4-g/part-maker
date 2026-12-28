"""Ask, build, measure, and send the findings back. Three ways to use the same number of tries, to see what really helps:

loop   after a miss, the model gets its program back with everything the checks found (sizes, holes, stress, weight)
again  after a miss, the model simply starts over without being told anything (the control: is it just more tries?)
shape  like loop, but with a checker that cannot simulate: it reports size, holes, shape and weight, and is content once
       those are right (what does the simulation itself add?). The final part is still judged by all checks.
"""
from maker import ask
from maker.families import request_text

TRIES = 4


def without_strength(report):
    """The report as a checker without a simulation would give it."""
    return dict({k: v for k, v in report.items() if k in ('weight', 'box')},
                checks={k: v for k, v in report['checks'].items() if k not in ('strength', 'stiffness')})


def content(report, mode):
    """Would this way of working stop here?"""
    if mode == 'shape':
        seen = without_strength(report)['checks']
        return all(c['ok'] for c in seen.values()) and 'weight' in seen
    return report['passed']


def score(report):
    """How far a try got: used only to pick which try to show when none passes."""
    return report['passed'] * 100 + sum(c['ok'] for c in report['checks'].values())


def one_try(spec, language, seed, number, mode, before, shop, folder):
    """before: (code, report) of the last try that had a program, or None. An answer without a program still costs a try."""
    text = request_text(spec)
    if number == 0 or mode == 'again' or not before:
        messages = ask.first_question(text, language)
    else:
        code, report = before
        messages = ask.repair_question(text, language, code, without_strength(report) if mode == 'shape' else report)
    answer = ask.chat(messages, seed * 1000 + number)
    code = ask.code_in(answer)
    if not code:  # it stopped after its first sentence: nothing was built or measured yet, so let it finish the same answer, once
        answer += '\n\n' + ask.chat(messages + [dict(role='assistant', content=answer), dict(role='user', content='Go on: now write the whole program in one code block.')], seed * 1000 + number)
        code = ask.code_in(answer)
    if not code:
        report = dict(passed=False, checks=dict(runs=dict(ok=False, problems=['the answer had no program in it'])))
        return dict(number=number, answer=answer, code=code, report=report, next=before)
    report = shop.make_and_grade(folder, ask.program(code, language), language, spec)
    return dict(number=number, answer=answer, code=code, report=report, next=(code, report))
