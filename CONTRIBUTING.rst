.. highlight:: shell

============
Contributing
============

Contributions are welcome, and they are greatly appreciated! Every little bit
helps, and credit will always be given.

You can contribute in many ways:

Types of Contributions
----------------------

Report Bugs
~~~~~~~~~~~

Report bugs at https://github.com/DiamondLightSource/vaxadium/issues

If you are reporting a bug, please include:

* Your operating system name and version.
* Any details about your local setup that might be helpful in troubleshooting.
* Detailed steps to reproduce the bug.

Fix Bugs
~~~~~~~~

Look through the GitHub issues for bugs. Anything tagged with "bug" and "help
wanted" is open to whoever wants to implement it.

Implement Features
~~~~~~~~~~~~~~~~~~

Look through the GitHub issues for features. Anything tagged with "enhancement"
and "help wanted" is open to whoever wants to implement it.

Write Documentation
~~~~~~~~~~~~~~~~~~~

Vaxadium could always use more documentation, whether as part of the
official Vaxadium docs, in docstrings, or even on the web in blog posts,
articles, and such.

Submit Feedback
~~~~~~~~~~~~~~~

The best way to send feedback is to file an issue at https://github.com/DiamondLightSource/vaxadium/issues

If you are proposing a feature:

* Explain in detail how it would work.
* Keep the scope as narrow as possible, to make it easier to implement.
* Remember that this is a volunteer-driven project, and that contributions
  are welcome :)

Get Started!
------------

Ready to contribute? Here's how to set up `vaxadium` for local development.

1. Fork the `vaxadium` repo on GitHub.
2. Clone your fork locally::

    $ git clone git@github.com:your_name_here/vaxadium.git

3. Open the repo in VS Code and choose **Reopen in Container**.

   The Dev Container will start automatically and install all dependencies via::

    $ uv sync --group testing --group style

   If you prefer not to use the Dev Container, install `uv
   <https://docs.astral.sh/uv/getting-started/installation/>`_ and run the
   same command manually from the repo root.

4. Create a branch for local development::

    $ git checkout -b name-of-your-bugfix-or-feature

   Now you can make your changes locally.

5. Commit your changes and push your branch to GitHub::

    $ git add .
    $ git commit -m "Your detailed description of your changes."
    $ git push origin name-of-your-bugfix-or-feature

6. Submit a pull request through the GitHub website.

Pull Request Guidelines
-----------------------

Before you submit a pull request, check that it meets these guidelines:

1. The pull request should include tests.
2. If the pull request adds functionality, the docs should be updated. Put
   your new functionality into a function with a docstring, and add the
   feature to the list in README.rst.
3. The pull request should work for every Python version listed in the
   classifiers in pyproject.toml.

Tips
----

To run the tests::

    $ uv run --group testing pytest

With coverage (matching CI)::

    $ uv run --group testing pytest --cov-report=term-missing --cov-config=pyproject.toml --cov=vaxadium --cov=tests

Making a Release
----------------

1. Update ``HISTORY.rst`` with the changes for the new version.
2. Create and push a git tag — the ``deploy-release`` GitHub Actions workflow
   will build and publish to PyPI automatically::

    $ git tag v<version>
    $ git push origin v<version>
