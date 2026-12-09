from eval.run_eval import hit_rank, summarize


def s(filename, page=None, sheet=None):
    return {"filename": filename, "page": page, "sheet": sheet}


def test_hit_rank_matches_file_and_location():
    sources = [s("a.pdf", page=1), s("b.xlsx", sheet="Q3"), s("a.pdf", page=2)]
    assert hit_rank(sources, [{"filename": "a.pdf", "page": 2}]) == 3
    assert hit_rank(sources, [{"filename": "b.xlsx", "sheet": "Q3"}]) == 2
    assert hit_rank(sources, [{"filename": "a.pdf"}]) == 1
    assert hit_rank(sources, [{"filename": "a.pdf", "page": 9}]) is None


def test_no_answer_questions():
    assert hit_rank([], []) == 1
    assert hit_rank([s("a.pdf")], []) is None


def test_summarize():
    results = [
        {"id": "a", "expected": [{"filename": "x"}], "rank": 1},
        {"id": "b", "expected": [{"filename": "x"}], "rank": 2},
        {"id": "c", "expected": [{"filename": "x"}], "rank": None},
        {"id": "d", "expected": [], "rank": 1},
        {"id": "e", "expected": [], "rank": None},
    ]
    summary = summarize(results)
    assert summary["recall_at_k"] == 2 / 3
    assert summary["mrr"] == (1 + 0.5) / 3
    assert summary["not_found_accuracy"] == 0.5
    assert summary["misses"] == ["c", "e"]
