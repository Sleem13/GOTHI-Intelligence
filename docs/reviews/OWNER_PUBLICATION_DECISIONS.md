# Owner decisions before stable release

| Decision | Evidence and action |
| --- | --- |
| Repository licensing | The repository has no first-party license selected. Decide whether to authorize an explicit reuse license or have counsel prepare a proprietary notice after rights are confirmed. Public GitHub visibility permits viewing and forking under GitHub's terms. [GitHub licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository) |
| Institutional intellectual property | Obtain a written decision on contributions, ownership, institutional name and approval to share or reuse materials. Keep the status as proposed while those decisions are pending. |
| Third-party material | Retain bundled Noto Sans Arabic's license notice, check the frontend font package and audit the licenses of direct and transitive dependencies before stable distribution. Include required notices once the distribution terms are chosen. [Bundled OFL notice](../../backend/gothi/assets/OFL.txt) |
| Personal commit metadata | Use the verified GitHub no-reply identity for future commits. Existing public history retains earlier metadata. Any request for historical removal needs explicit approval and a separate assessment of existing copies. [GitHub commit email guidance](https://docs.github.com/en/account-and-profile/concepts/email-addresses) |

These decisions remain open for the owner and relevant rights holders. Routine sanitized candidate review can proceed.
