// Commits conventionnels (QR-11) : type(portée): F-xx|B-xx|T-xx description
export default {
  extends: ["@commitlint/config-conventional"],
  rules: {
    "subject-case": [0],
    "header-max-length": [2, "always", 100],
  },
};
