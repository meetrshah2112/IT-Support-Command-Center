.PHONY: run eval test
run:
	uvicorn app.main:app --reload

eval:
	python eval/run_eval.py

test:
	python -m unittest discover -s tests -v
