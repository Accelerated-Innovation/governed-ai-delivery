Feature: CRLF line endings

  Background:
    Given the index is empty

  @scenario:first
  Scenario: First
    When a baseline is ingested
    Then it is indexed

  Scenario: Second and derived
    When it is ingested twice
    Then nothing changes
