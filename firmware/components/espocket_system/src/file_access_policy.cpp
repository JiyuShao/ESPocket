#include "espocket/file_access_policy.hpp"

#include <system_error>

namespace espocket {

std::expected<FileAccessPolicy, std::string> FileAccessPolicy::create(
    std::filesystem::path root,
    std::vector<std::filesystem::path> protected_roots
)
{
    root = root.lexically_normal();
    if (!root.is_absolute()) return std::unexpected("Files root must be absolute");
    if (root == root.parent_path()) return std::unexpected("Files root is invalid");

    for (auto &protected_root : protected_roots) {
        protected_root = protected_root.lexically_normal();
        if (!protected_root.is_absolute() || protected_root == root ||
                !FileAccessPolicy(root, {}).within(protected_root, root)) {
            return std::unexpected("Protected Files root must be inside the selected volume");
        }
    }
    return FileAccessPolicy(std::move(root), std::move(protected_roots));
}

bool FileAccessPolicy::within(
    const std::filesystem::path &path,
    const std::filesystem::path &ancestor
) const
{
    auto path_it = path.begin();
    auto ancestor_it = ancestor.begin();
    for (; ancestor_it != ancestor.end(); ++ancestor_it, ++path_it) {
        if (path_it == path.end() || *path_it != *ancestor_it) return false;
    }
    return true;
}

bool FileAccessPolicy::protected_path(const std::filesystem::path &path) const
{
    for (const auto &protected_root : protected_roots_) {
        if (within(path, protected_root) || within(protected_root, path)) return true;
    }
    return false;
}

std::expected<void, std::string> FileAccessPolicy::reject_symlink_components(
    const std::filesystem::path &path
) const
{
    std::error_code error;
    // Check the root as well as every existing child. A non-existent final
    // component is valid for rename, but an existing symlink is never a path
    // boundary for a user operation.
    auto current = root_;
    const auto relative = path.lexically_relative(root_);
    for (const auto &component : relative) {
        current /= component;
        const auto status = std::filesystem::symlink_status(current, error);
        if (error) {
            if (error == std::errc::no_such_file_or_directory) {
                error.clear();
                break;
            }
            return std::unexpected("Failed to inspect Files path: " + error.message());
        }
        if (std::filesystem::is_symlink(status)) {
            return std::unexpected("Files path must not contain symbolic links");
        }
    }
    return {};
}

std::expected<std::filesystem::path, std::string> FileAccessPolicy::validate_path(
    const std::filesystem::path &path
) const
{
    if (!path.is_absolute()) return std::unexpected("Files path must be absolute");
    const auto normalized = path.lexically_normal();
    if (!within(normalized, root_)) return std::unexpected("Files path escapes the selected volume");
    if (auto safe = reject_symlink_components(normalized); !safe) return std::unexpected(safe.error());
    return normalized;
}

std::expected<std::filesystem::path, std::string> FileAccessPolicy::validate_browse(
    const std::filesystem::path &path
) const
{
    return validate_path(path);
}

std::expected<void, std::string> FileAccessPolicy::validate_remove(
    const std::filesystem::path &path
) const
{
    auto validated = validate_path(path);
    if (!validated) return std::unexpected(validated.error());
    if (*validated == root_ || protected_path(*validated)) {
        return std::unexpected("Files path is protected");
    }
    return {};
}

std::expected<void, std::string> FileAccessPolicy::validate_rename(
    const std::filesystem::path &from,
    const std::filesystem::path &to
) const
{
    auto source = validate_path(from);
    if (!source) return std::unexpected(source.error());
    auto destination = validate_path(to);
    if (!destination) return std::unexpected(destination.error());
    if (*source == root_ || protected_path(*source) || protected_path(*destination)) {
        return std::unexpected("Files rename touches a protected path");
    }
    if (within(*destination, *source)) {
        return std::unexpected("Files rename destination is inside the source");
    }
    return {};
}

} // namespace espocket
