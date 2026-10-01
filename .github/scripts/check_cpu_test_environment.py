"""Fail CI if dependency resolution installed a GPU runtime."""


def environment_errors(torch_cuda, package_names):
    errors = []
    if torch_cuda is not None:
        errors.append(f"Expected CPU PyTorch; torch.version.cuda={torch_cuda}")
    accelerator_packages = sorted(
        name for name in package_names
        if name.lower().replace("_", "-").startswith(("nvidia-", "cuda-"))
        or name.lower() == "triton"
    )
    if accelerator_packages:
        errors.append("Unexpected GPU packages: " + ", ".join(accelerator_packages))
    return errors


if __name__ == "__main__":
    import importlib.metadata

    import torch

    problems = environment_errors(
        torch.version.cuda,
        [dist.metadata["Name"] for dist in importlib.metadata.distributions()
         if dist.metadata["Name"]],
    )
    if problems:
        raise SystemExit("\n".join(problems))
    print(f"CPU test environment verified: torch {torch.__version__}")
