import torch


def occluded_patch_count(num_patches: int, ratio: float) -> int:
    """将遮挡比例转换为整数 Patch 数量。"""
    if num_patches < 1:
        raise ValueError("num_patches 必须为正整数")
    if not 0.0 <= ratio <= 1.0:
        raise ValueError("遮挡比例必须位于 [0, 1]")
    return int(round(num_patches * ratio))


def patch_mask(
    batch_size: int,
    grid_size: int,
    ratio: float,
    seed: int,
    device: torch.device | str = "cpu",
) -> torch.Tensor:
    """生成形状为 (B, 1, G, G) 的布尔 Patch 掩码。"""
    if batch_size < 1 or grid_size < 1:
        raise ValueError("batch_size 和 grid_size 必须为正整数")
    count = occluded_patch_count(grid_size * grid_size, ratio)
    mask = torch.zeros((batch_size, 1, grid_size, grid_size), dtype=torch.bool)
    generator = torch.Generator(device="cpu")
    generator.manual_seed(seed)
    for index in range(batch_size):
        chosen = torch.randperm(grid_size * grid_size, generator=generator)[:count]
        mask[index, 0].view(-1)[chosen] = True
    return mask.to(device)


def apply_occlusion(
    images: torch.Tensor,
    patch_size: int,
    ratio: float,
    seed: int,
    fill_value: float = 0.0,
) -> tuple[torch.Tensor, torch.Tensor]:
    """遮挡完整 Patch，返回遮挡后的图像与二值像素掩码。"""
    if images.ndim != 4:
        raise ValueError("images 必须是形状为 (B, C, H, W) 的张量")
    batch_size, _, height, width = images.shape
    if height % patch_size != 0 or width % patch_size != 0:
        raise ValueError("图像高宽必须能够被 patch_size 整除")
    if ratio == 0.0:
        mask = torch.zeros_like(images[:, :1], dtype=torch.bool)
        return images.clone(), mask
    grid_height, grid_width = height // patch_size, width // patch_size
    count = occluded_patch_count(grid_height * grid_width, ratio)
    generator = torch.Generator(device="cpu")
    output = images.clone()
    pixel_mask = torch.zeros((batch_size, 1, height, width), dtype=torch.bool, device=images.device)
    for index in range(batch_size):
        generator.manual_seed(seed + index)
        chosen = torch.randperm(grid_height * grid_width, generator=generator)[:count]
        rows = torch.div(chosen, grid_width, rounding_mode="floor")
        columns = chosen.remainder(grid_width)
        for row, column in zip(rows.tolist(), columns.tolist()):
            top, left = row * patch_size, column * patch_size
            output[index, :, top:top + patch_size, left:left + patch_size] = fill_value
            pixel_mask[index, :, top:top + patch_size, left:left + patch_size] = True
    return output, pixel_mask


def make_grid_images(images: torch.Tensor, patch_size: int) -> torch.Tensor:
    """将标准化图像反算为 [0, 1]，并在 Patch 边界绘制浅色网格。"""
    mean = images.new_tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
    std = images.new_tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
    display = (images * std + mean).clamp(0.0, 1.0)
    output = display.clone()
    height, width = images.shape[-2:]
    for row in range(0, height, patch_size):
        output[:, :, row:min(row + 1, height), :] = 0.85
    for column in range(0, width, patch_size):
        output[:, :, :, column:min(column + 1, width)] = 0.85
    return output
