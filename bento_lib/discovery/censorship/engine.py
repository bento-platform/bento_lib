import itertools
from functools import partial

from ..models.config import RULES_NO_PERMISSIONS, DiscoveryConfigRules
from .models import CensorshipRule

__all__ = ["CensorshipEngine"]


class CensorshipEngine:
    def __init__(self, base_rules: list[CensorshipRule] | None):
        self._base_rules = base_rules or []  # base rules for this instance of the engine, applied to every evaluation

    @staticmethod
    def _rule_applies(queried_fields: dict[str, frozenset[str]], rule: CensorshipRule) -> bool:
        lookup = {
            a.tags: {
                "count": a.count,
                "matches": {field_id for field_id, field_tags in queried_fields.items() if a.tags <= field_tags},
            }
            for a in rule.allow
        }

        # TODO: figure out if rule applies - subset sum problem?

        return True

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

        rule_applies = partial(self._rule_applies, queried_fields)

        for rule in filter(rule_applies, itertools.chain(self._base_rules, rules)):
            # Our rules can only "widen" in permissions, not "narrow". This is by design, in order to enforce a
            # "deny-by-default" behaviour with progressive opening-up of permissions based on explicit rules.

            if rule.count_rounding is not None:
                res.count_rounding = min(rule.count_rounding, res.count_rounding)
            if rule.count_threshold is not None:
                res.count_threshold = min(rule.count_threshold, res.count_threshold)
            if rule.max_query_parameters is not None:
                res.max_query_parameters = max(rule.max_query_parameters, res.max_query_parameters)

        return res
