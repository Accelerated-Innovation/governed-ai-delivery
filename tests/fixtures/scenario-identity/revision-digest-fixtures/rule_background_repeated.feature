Feature: A Rule with two Backgrounds

  Rule: The rule

    Background:
      Given a held baseline

    Background:
      Given a repository

    @scenario:only
    Scenario: Only
      When it is ingested
