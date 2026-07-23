// swift-tools-version: 6.0

import PackageDescription

let package = Package(
    name: "NSCBuilderApp",
    platforms: [
        .macOS(.v14)
    ],
    products: [
        .executable(
            name: "NSCBuilderApp",
            targets: ["NSCBuilderApp"]
        )
    ],
    dependencies: [
        .package(
            url: "https://github.com/apple/swift-testing.git",
            revision: "5ee435b15ad40ec1f644b5eb9d247f263ccd2170"
        )
    ],
    targets: [
        .executableTarget(
            name: "NSCBuilderApp"
        ),
        .testTarget(
            name: "NSCBuilderAppTests",
            dependencies: [
                "NSCBuilderApp",
                .product(name: "Testing", package: "swift-testing")
            ]
        )
    ]
)
