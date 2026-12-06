"""python -m src.ledger : build the ledger from data/raw, write data/ledger, print the scorecard."""

from src.ledger import ledger
from src.ledger.score import format_scorecard, load_truth, score

tables = ledger.build()
ledger.write(tables)
truth, traps = load_truth()
print(format_scorecard(score(tables["lines"], tables["flags"], truth, traps)))
