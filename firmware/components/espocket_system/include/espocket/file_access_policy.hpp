#pragma once

#include <expected>
#include <filesystem>
#include <string>
#include <utility>
#include <vector>

namespace espocket {

/**
 * Product-side boundary for a future Files adapter.
 *
 * Storage remains the owner of the actual operation. This class only checks
 * that a user-facing path stays on the selected volume and does not mutate a
 * Core/package/private subtree before the request reaches Storage.
 */
class FileAccessPolicy final {
public:
    static std::expected<FileAccessPolicy, std::string> create(
        std::filesystem::path root,
        std::vector<std::filesystem::path> protected_roots
    );

    std::expected<std::filesystem::path, std::string> validate_browse(
        const std::filesystem::path &path
    ) const;
    std::expected<void, std::string> validate_remove(
        const std::filesystem::path &path
    ) const;
    std::expected<void, std::string> validate_rename(
        const std::filesystem::path &from,
        const std::filesystem::path &to
    ) const;

    const std::filesystem::path &root() const { return root_; }

private:
    FileAccessPolicy(
        std::filesystem::path root,
        std::vector<std::filesystem::path> protected_roots
    ) : root_(std::move(root)), protected_roots_(std::move(protected_roots)) {}

    std::expected<std::filesystem::path, std::string> validate_path(
        const std::filesystem::path &path
    ) const;
    bool within(
        const std::filesystem::path &path,
        const std::filesystem::path &ancestor
    ) const;
    bool protected_path(const std::filesystem::path &path) const;
    std::expected<void, std::string> reject_symlink_components(
        const std::filesystem::path &path
    ) const;

    std::filesystem::path root_;
    std::vector<std::filesystem::path> protected_roots_;
};

} // namespace espocket
