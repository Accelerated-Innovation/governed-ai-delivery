Feature: A doc string holding a line that begins with a hash

  Scenario: The payload keeps its hash line
    Given the payload
      """
      # this line is content, not a comment
      """
    # this line is a comment, and is dropped
    Then it is indexed
