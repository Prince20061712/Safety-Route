"""Algorithmic fairness evaluation metrics across demographic groups."""

from __future__ import annotations

from typing import Union

import numpy as np

from src.utils.logger import get_logger

logger = get_logger(__name__)


def demographic_parity_diff(
    scores: Union[np.ndarray, list],
    groups: Union[np.ndarray, list],
    threshold: float = 0.5,
) -> float:
    """Calculate Demographic Parity Difference (Statistical Parity Difference).

    Measures the absolute difference in high-risk prediction rates across binary demographic groups:
        | P(Score >= tau | Group = A) - P(Score >= tau | Group = B) |

    A score near 0.0 indicates demographic parity.

    Args:
        scores: Continuous predicted risk scores in range [0, 1].
        groups: Binary group membership array (e.g. 0 for baseline group, 1 for protected group).
        threshold: Risk decision threshold tau (default 0.5).

    Returns:
        Demographic parity difference as a float.
    """
    scores_arr = np.asarray(scores, dtype=float)
    groups_arr = np.asarray(groups)

    unique_groups = np.unique(groups_arr)
    if len(unique_groups) < 2:
        logger.warning(
            "Fewer than 2 distinct demographic groups found for parity calculation."
        )
        return 0.0

    g0_mask = groups_arr == unique_groups[0]
    g1_mask = groups_arr == unique_groups[1]

    rate_g0 = float(np.mean(scores_arr[g0_mask] >= threshold))
    rate_g1 = float(np.mean(scores_arr[g1_mask] >= threshold))

    dp_diff = abs(rate_g0 - rate_g1)
    logger.debug(
        f"Demographic parity rates: Group 0 = {rate_g0:.4f}, Group 1 = {rate_g1:.4f} (Diff = {dp_diff:.4f})"
    )
    return round(dp_diff, 4)


def equal_opportunity_diff(
    scores: Union[np.ndarray, list],
    targets: Union[np.ndarray, list],
    groups: Union[np.ndarray, list],
    threshold: float = 0.5,
) -> float:
    """Calculate Equal Opportunity Difference (True Positive Rate Difference).

    Measures the absolute difference in True Positive Rates (sensitivity / recall) across groups:
        | TPR(Group = A) - TPR(Group = B) |

    Where:
        TPR = P(Score >= tau | Target = 1, Group = g)

    Args:
        scores: Continuous predicted risk scores in range [0, 1].
        targets: Binary ground truth high-hazard indicator (1 for actual hotspot, 0 otherwise).
        groups: Binary group membership array.
        threshold: Risk decision threshold tau (default 0.5).

    Returns:
        Equal opportunity difference as a float.
    """
    scores_arr = np.asarray(scores, dtype=float)
    targets_arr = np.asarray(targets, dtype=int)
    groups_arr = np.asarray(groups)

    unique_groups = np.unique(groups_arr)
    if len(unique_groups) < 2:
        return 0.0

    tpr_list = []
    for g in unique_groups[:2]:
        mask_pos = (groups_arr == g) & (targets_arr == 1)
        if np.sum(mask_pos) == 0:
            tpr_list.append(0.0)
        else:
            tpr = float(np.mean(scores_arr[mask_pos] >= threshold))
            tpr_list.append(tpr)

    eq_opp_diff = abs(tpr_list[0] - tpr_list[1])
    logger.debug(
        f"Equal opportunity TPRs: Group 0 = {tpr_list[0]:.4f}, Group 1 = {tpr_list[1]:.4f} (Diff = {eq_opp_diff:.4f})"
    )
    return round(eq_opp_diff, 4)
