// SPDX-License-Identifier: GPL-2.0-only
/*
 * ASTRA OS experimental Sentinel LSM
 *
 * Copyright (C) 2026 ASTRA OS Project. All Rights Reserved.
 * Capability guard and audit-hook prototype. This is not an MLS implementation.
 */

#include <linux/init.h>
#include <linux/kernel.h>
#include <linux/lsm_hooks.h>
#include <linux/security.h>
#include <linux/fs.h>
#include <linux/seq_file.h>
#include <linux/uaccess.h>
#include <linux/cred.h>
#include <linux/sched.h>
#include <linux/ptrace.h>
#include <linux/binfmts.h>
#include <linux/mount.h>
#include <linux/path.h>
#include <linux/dcache.h>
#include <uapi/linux/lsm.h>

#define ASTRA_VERSION_MAJOR	1
#define ASTRA_VERSION_MINOR	0
#define ASTRA_VERSION_PATCH	0
#define ASTRA_VERSION_STR	"ASTRA OS Sentinel v1.0.0 [experimental]"
#define ASTRA_CLEARANCE_STR	"unsupported (not MLS)"
#define ASTRA_CODENAME		"Astra Primus"

static int astra_enforcing = 1;

static int astra_ptrace_access_check(struct task_struct *child, unsigned int mode)
{
	if (!capable(CAP_SYS_PTRACE)) {
		pr_notice_ratelimited(
			"[ASTRA-SENTINEL] DENIED ptrace by %s (pid %d) -> %s (pid %d) mode=0x%x\n",
			current->comm, current->pid,
			child->comm, child->pid, mode);
		return -EPERM;
	}
	return 0;
}

static int astra_bprm_creds_for_exec(struct linux_binprm *bprm)
{
	if (bprm->cred->uid.val == 0) {
		pr_info_ratelimited(
			"[ASTRA-SENTINEL] Privileged exec: %s (uid=0 inode=%lu)\n",
			bprm->filename,
			bprm->file ? file_inode(bprm->file)->i_ino : 0);
	}
	return 0;
}

static int astra_task_alloc(struct task_struct *task, unsigned long clone_flags)
{
	if (current_cred()->uid.val == 0) {
		pr_debug("[ASTRA-SENTINEL] Process fork by root: %s (pid %d) flags=0x%lx\n",
			 current->comm, current->pid, clone_flags);
	}
	return 0;
}

static int astra_sb_mount(const char *dev_name, const struct path *path,
			  const char *type, unsigned long flags, void *data)
{
	if (!capable(CAP_SYS_ADMIN)) {
		pr_notice_ratelimited(
			"[ASTRA-SENTINEL] DENIED mount by %s (pid %d uid %d): %s -> %s\n",
			current->comm, current->pid,
			current_cred()->uid.val,
			dev_name ? dev_name : "(none)",
			type ? type : "(none)");
		return -EPERM;
	}
	return 0;
}

static struct security_hook_list astra_hooks[] __ro_after_init = {
	LSM_HOOK_INIT(ptrace_access_check, astra_ptrace_access_check),
	LSM_HOOK_INIT(bprm_creds_for_exec, astra_bprm_creds_for_exec),
	LSM_HOOK_INIT(task_alloc,          astra_task_alloc),
	LSM_HOOK_INIT(sb_mount,            astra_sb_mount),
};

static const struct lsm_id astra_lsmid = {
	.name = "astra",
	.id = LSM_ID_ASTRA,
};

static ssize_t astra_status_read(struct file *filp, char __user *buf,
				 size_t count, loff_t *ppos)
{
	char status_msg[512];
	int len;

	len = scnprintf(status_msg, sizeof(status_msg),
		"ASTRA SENTINEL STATUS\n"
		"Mode:      %s\n"
		"Clearance: %s\n"
		"Codename:  %s\n"
		"Hooks:     4 active (ptrace,exec,fork,mount)\n",
		astra_enforcing ? "ENFORCING" : "PERMISSIVE",
		ASTRA_CLEARANCE_STR,
		ASTRA_CODENAME);

	return simple_read_from_buffer(buf, count, ppos, status_msg, len);
}

static const struct file_operations astra_status_ops = {
	.read = astra_status_read,
	.llseek = generic_file_llseek,
};

static ssize_t astra_version_read(struct file *filp, char __user *buf,
				  size_t count, loff_t *ppos)
{
	char ver_msg[128];
	int len;

	len = scnprintf(ver_msg, sizeof(ver_msg),
		"ASTRA OS Sentinel %d.%d.%d (%s)\n",
		ASTRA_VERSION_MAJOR, ASTRA_VERSION_MINOR,
		ASTRA_VERSION_PATCH, ASTRA_CODENAME);

	return simple_read_from_buffer(buf, count, ppos, ver_msg, len);
}

static const struct file_operations astra_version_ops = {
	.read = astra_version_read,
	.llseek = generic_file_llseek,
};

static struct dentry *astra_dir;

static int __init astra_secfs_init(void)
{
	struct dentry *status_file, *version_file;

	astra_dir = securityfs_create_dir("astra", NULL);
	if (IS_ERR(astra_dir))
		return PTR_ERR(astra_dir);

	status_file = securityfs_create_file("status", 0444, astra_dir, NULL,
					     &astra_status_ops);
	if (IS_ERR(status_file))
		goto err_status;

	version_file = securityfs_create_file("version", 0444, astra_dir, NULL,
					      &astra_version_ops);
	if (IS_ERR(version_file))
		goto err_version;

	pr_info("[ASTRA-SENTINEL] Securityfs mounted: /sys/kernel/security/astra/{status,version}\n");
	return 0;

err_version:
	securityfs_remove(status_file);
err_status:
	securityfs_remove(astra_dir);
	return -ENOMEM;
}

static int __init astra_init(void)
{
	pr_info("[ASTRA-SENTINEL] %s\n", ASTRA_VERSION_STR);
	pr_info("[ASTRA-SENTINEL] Hooks: ptrace_guard, exec_audit, fork_monitor, mount_guard\n");
	pr_info("[ASTRA-SENTINEL] Mode: %s\n", astra_enforcing ? "ENFORCING" : "PERMISSIVE");

	security_add_hooks(astra_hooks, ARRAY_SIZE(astra_hooks), &astra_lsmid);
	return 0;
}

DEFINE_LSM(astra) = {
	.id = &astra_lsmid,
	.init = astra_init,
	.initcall_core = astra_secfs_init,
};
