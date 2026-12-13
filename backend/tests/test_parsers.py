import pytest

from app.parsers import registry
from app.parsers.base import ParseError, StatementDocument, StatementParser, to_cents
from app.parsers.general import GeneralBankParser
from app.parsers.registry import find_parser, institution_parsers

BANK_STATEMENT = StatementDocument.from_text("Checking\nBeginning balance $0.00")


class MatchesEverything(StatementParser):
    def matches(self, document):
        return True

    def parse(self, document):
        raise NotImplementedError


@pytest.mark.parametrize(
    ("text", "cents"),
    [("$1,234.56", 123456), ("-12.00", -1200), ("-$12.00", -1200), ("(12.00)", -1200), ("12.00-", -1200)],
)
def test_to_cents(text, cents):
    assert to_cents(text) == cents


def test_to_cents_rejects_other_text():
    with pytest.raises(ParseError):
        to_cents("n/a")


def test_template_is_not_used_as_a_parser():
    names = {type(parser).__name__ for parser in institution_parsers()}
    assert not names & {"TemplateParser", "StatementParser"}


def test_institution_parser_wins_over_general_reader(monkeypatch):
    assert isinstance(find_parser(BANK_STATEMENT), GeneralBankParser)
    monkeypatch.setattr(registry, "institution_parsers", lambda: (MatchesEverything(),))
    assert isinstance(find_parser(BANK_STATEMENT), MatchesEverything)


def test_two_matching_parsers_are_an_error(monkeypatch):
    parsers = (MatchesEverything(), MatchesEverything())
    monkeypatch.setattr(registry, "institution_parsers", lambda: parsers)
    with pytest.raises(ParseError, match="More than one parser"):
        find_parser(BANK_STATEMENT)
