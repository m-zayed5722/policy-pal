"""Test configuration and fixtures."""

import pytest


@pytest.fixture
def sample_policy_text():
    """Sample policy document text for testing."""
    return """
Policy Number: POL-123456

1. Coverage

This Life Insurance Policy provides coverage for the insured individual
in the amount specified in the policy declarations.

2. Exclusions

2.1 Travel Exclusions

The policy excludes coverage for deaths occurring during:
- Travel to high-risk regions as designated by the US State Department
- Participation in extreme sports including skydiving, BASE jumping
- Commercial aviation activities

2.2 Pre-existing Conditions

Any condition that existed prior to policy inception is excluded from
coverage for the first 24 months of the policy term.

3. Benefits

Death Benefit: Full coverage amount paid to beneficiaries
Accidental Death: Double indemnity for accidental deaths
Terminal Illness: Accelerated benefit available upon diagnosis

4. Premium Information

Base premium is calculated based on:
- Age of insured at policy inception
- Tobacco use status
- Coverage amount selected
- Optional riders selected

5. Claims Process

To file a claim:
1. Contact claims department within 30 days
2. Submit death certificate
3. Complete claim forms
4. Provide beneficiary information
"""


@pytest.fixture
def sample_chunks():
    """Sample retrieved chunks for testing."""
    return [
        {
            "_id": "chunk_1",
            "doc_id": "policy_123",
            "section": "Exclusions > Travel",
            "text": "The policy excludes coverage for deaths during travel to high-risk regions.",
            "policy_type": "Life",
            "jurisdiction": "CA",
            "score": 0.92,
        },
        {
            "_id": "chunk_2",
            "doc_id": "policy_123",
            "section": "Coverage",
            "text": "This Life Insurance Policy provides coverage as specified.",
            "policy_type": "Life",
            "jurisdiction": "CA",
            "score": 0.85,
        },
    ]
