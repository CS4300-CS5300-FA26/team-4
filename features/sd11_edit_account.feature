# SD-11: Account Management - Editing an Account

Feature: Edit account details (User Story SD-11)
  As a user with an account
  I want to edit the details of my account
  So that I can customize my account accurately

  Background:
    Given I have an account
    And I am logged into my account

  Scenario: View available account details to edit
    When I click edit account details
    Then I should see a list of details I can change
    And the list should include email, profile picture, and password

  Scenario: Edit and save email
    When I click edit email
    Then I should see a place to enter a new email
    When I enter a new email address
    And I save my email changes
    Then I should see my updated email on my profile

  Scenario: Edit and save profile picture
    When I click edit profile picture
    Then I should see a place to upload a new profile picture
    When I upload a new profile picture
    And I save my profile picture changes
    Then I should see my updated profile picture on my profile

  Scenario: Edit and save password
    When I click edit password
    Then I should see a place to enter a new password
    When I enter a new password
    And I save my password changes
    Then my new password should work
    And my old password should no longer work

  Scenario: Unauthenticated users cannot view account edit pages
    When I log out
    Then I should be redirected when I try to view or submit account changes