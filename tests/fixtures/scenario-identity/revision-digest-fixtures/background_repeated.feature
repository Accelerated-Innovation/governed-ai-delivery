Feature: Two feature-level Backgrounds

  Background:
    Given the index is empty

  Background:
    Given a repository

  @scenario:only
  Scenario: Only
    When it is ingested
