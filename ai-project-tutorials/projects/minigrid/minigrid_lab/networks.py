import torch
from torch import nn
from torch.nn import functional as F
from stable_baselines3.common.torch_layers import BaseFeaturesExtractor


class MiniGridFeaturesExtractor(BaseFeaturesExtractor):
    def __init__(self, observation_space, features_dim=128):
        super().__init__(observation_space, features_dim)
        image_space = observation_space.spaces["image"]
        direction_space = observation_space.spaces["direction"]
        channels, height, width = image_space.shape

        self.cnn = nn.Sequential(
            nn.Conv2d(channels, 16, kernel_size=2),
            nn.ReLU(),
            nn.Conv2d(16, 32, kernel_size=2),
            nn.ReLU(),
            nn.Conv2d(32, 64, kernel_size=2),
            nn.ReLU(),
            nn.Flatten(),
        )
        with torch.no_grad():
            sample = torch.zeros(1, channels, height, width)
            cnn_output_dim = self.cnn(sample).shape[1]

        self.direction_projection = nn.Linear(direction_space.n, 8)
        self.linear = nn.Sequential(
            nn.Linear(cnn_output_dim + 8, features_dim),
            nn.ReLU(),
        )

    def forward(self, observations):
        image = observations["image"].float() / 255.0
        direction = observations["direction"]
        if direction.ndim == 3:
            direction = direction.squeeze(1)
        if direction.ndim == 1 or direction.shape[-1] != self.direction_projection.in_features:
            direction = F.one_hot(direction.long().reshape(-1), num_classes=self.direction_projection.in_features)
        direction_features = self.direction_projection(direction.float())
        cnn_features = self.cnn(image)
        return self.linear(torch.cat([cnn_features, direction_features], dim=1))
