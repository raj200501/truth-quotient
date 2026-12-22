"""Mainprise: measure what an AI-approval lane lets through.

A verifiable random share of the lane's merged PRs is held out for a human audit; the Running Fix reports escaped
failures per 1,000 lane PRs with intervals, always in stated label units. Mainprise never casts an approval, never gates
a merge, and reads PR metadata only.
"""
__version__ = "0.2.0"
