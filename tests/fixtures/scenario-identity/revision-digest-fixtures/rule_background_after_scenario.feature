Feature: A Rule's Background after a scenario of that Rule

  Rule: The rule

    @scenario:first
    Scenario: First
      Given a baseline tag

    Background:
      Given a held baseline

    @scenario:second
    Scenario: Second
      When it is ingested
