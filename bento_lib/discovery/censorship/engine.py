import itertools

from ..models.config import RULES_NO_PERMISSIONS, DiscoveryConfigRules
from .models import CensorshipRule

__all__ = ["CensorshipEngine"]


class CensorshipEngine:
    def __init__(self, base_rules: list[CensorshipRule] | None):
        self._base_rules = base_rules or []  # base rules for this instance of the engine, applied to every evaluation

    def evaluate(self, queried_fields: dict[str, frozenset[str]], rules: list[CensorshipRule]) -> DiscoveryConfigRules:
        """
        Evaluate a final set of censorship rules based on a set of fields {field ID --> frozen set of tags} and rules to
        apply to these fields.
        :param queried_fields: a dictionary of {field ID: frozenset of tags}
        :param rules: a list of censorship rules to apply to the query, combined with the base rules.
        :return:
        """

        # TODO: inverted tag data structure

        res = RULES_NO_PERMISSIONS.model_copy()

        # TODO: figure out how to handle selections, since we can get multiple possibilities for the same tag selects.
        #  there is hopefully a way to do this efficiently via some kind of include/exclude dynamic programming?

        for r in itertools.chain(self._base_rules, rules):
            pass  # TODO

        return res
