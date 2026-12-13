"""Readers that work for any institution, used when no specific parser matches."""

from app.parsers.general.bank import GeneralBankParser
from app.parsers.general.credit_card import GeneralCreditCardParser

GENERAL_PARSERS = (GeneralBankParser(), GeneralCreditCardParser())
