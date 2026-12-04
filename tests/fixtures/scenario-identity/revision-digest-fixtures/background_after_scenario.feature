Feature: A feature-level Background after a scenario

  @scenario:first
  Scenario: First
    Given a baseline tag

  Background:
    Given the index is empty

  @scenario:second
  Scenario: Second
    When it is ingested
