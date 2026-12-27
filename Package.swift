// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "Rotlicht",
    platforms: [.macOS(.v13)],
    targets: [
        .executableTarget(name: "Rotlicht")
    ]
)
