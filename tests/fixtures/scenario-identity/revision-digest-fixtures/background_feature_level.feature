Feature: A feature-level Background

  Background:
    Given the index is empty

  @scenario:outside-any-rule
  Scenario: Outside any rule
    When a baseline is ingested
    Then it is indexed

  Rule: Scenarios under a rule are governed too

    Scenario: Inside a rule
      When a baseline is ingested twice
      Then nothing changes
