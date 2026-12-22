import itertools

from .models import CensorshipRule

__all__ = ["CensorshipEngine"]


class CensorshipEngine:
    def __init__(self, base_rules: list[CensorshipRule] | None):
        self._base_rules = base_rules or []

    def evaluate(self, queried_fields: dict[str, frozenset[str]], rules: list[CensorshipRule]):
        """
        Evaluate a final set of censorship rules based on a set of fields {field ID --> frozen set of tags} and rules to
        apply to these fields.
        :param queried_fields: a dictionary of {field ID: frozenset of tags}
        :param rules: a list of censorship rules to apply to the query, combined with the base rules.
        :return:
        """

        # TODO: inverted tag data structure

        for r in itertools.chain(self._base_rules, rules):
            pass

        raise NotImplementedError()
