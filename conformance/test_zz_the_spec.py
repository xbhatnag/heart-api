"""The last file the suite runs (by its name), once every other test has made its requests: did the server, in all of them,
answer what spec/openapi.yaml says it answers? See spec_watch.py for what is checked."""


def test_every_response_the_suite_received_is_what_the_spec_declares(api):
    assert api.watch.seen > 0, "no responses were checked"
    problems = sorted(api.watch.problems)
    assert not problems, f"{len(problems)} way(s) the server and the spec disagree (out of {api.watch.seen} responses):\n" + "\n".join(problems[:40])
