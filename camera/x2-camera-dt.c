// SPDX-License-Identifier: GPL-2.0-only
/*
 * Adds the camera nodes of x2-camera-dt.dts to the device tree of the running
 * HP Chromebook x2 11 (google-coachz). The kernel is built without
 * CONFIG_OF_OVERLAY, but with CONFIG_OF_DYNAMIC, whose change sets do the work;
 * the platform bus then makes the devices by itself.
 *
 * Everything is checked before the first change. There is no unloading: the
 * nodes stay until the next restart.
 */
#include <linux/clk.h>
#include <linux/clk-provider.h>
#include <linux/io.h>
#include <linux/irq.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_address.h>
#include <linux/of_clk.h>
#include <linux/of_fdt.h>
#include <linux/of_irq.h>
#include <linux/regmap.h>
#include <linux/slab.h>
#include <linux/syscore_ops.h>
#include <dt-bindings/clock/qcom,gcc-sc7180.h>
#include "clk-branch.h"	/* from drivers/clk/qcom */
#include "x2-camera-dtb.h"	/* x2_camera_dtb[], made by the build script */

#define X2_FIRST_PHANDLE	0x1000	/* for base nodes that have none */
#define X2_LAST_PHANDLE		0x2fff	/* the .dts uses 0x2001 and up */
#define X2_MAX_LABELS		32

static struct of_changeset x2_changeset;
static struct { struct device_node *np; phandle ph; } x2_new[X2_MAX_LABELS];
static int x2_new_count;

static struct device_node *x2_child(struct device_node *parent, const char *name,
				    size_t len)
{
	struct device_node *np;

	for (np = parent->child; np; np = np->sibling) {
		const char *base = kbasename(np->full_name);

		if (strlen(base) == len && !strncmp(base, name, len))
			return np;
	}
	return NULL;
}

/* "/a/b:property:offset" in our own tree: put the phandle there */
static int x2_put(struct device_node *root, const char *where, phandle ph)
{
	const char *colon = strchr(where, ':'), *p = where, *name;
	struct device_node *np = root;
	struct property *prop;
	size_t len;
	u32 off;

	if (!colon)
		return -EINVAL;
	while (p < colon) {
		p++;	/* the slash */
		len = strcspn(p, "/:");
		if (len)
			np = x2_child(np, p, len);
		if (!np)
			return -ENOENT;
		p += len;
	}
	name = colon + 1;
	colon = strchr(name, ':');
	if (!colon || kstrtou32(colon + 1, 10, &off))
		return -EINVAL;
	len = colon - name;
	for (prop = np->properties; prop; prop = prop->next)
		if (strlen(prop->name) == len && !strncmp(prop->name, name, len))
			break;
	if (!prop || off % 4 || off + 4 > prop->length)
		return -EINVAL;
	((__be32 *)prop->value)[off / 4] = cpu_to_be32(ph);
	return 0;
}

static int x2_resolve(struct device_node *root)
{
	struct device_node *fixups = x2_child(root, "__fixups__", 10);
	struct device_node *paths = x2_child(root, "x2-paths", 8);
	phandle next = X2_FIRST_PHANDLE;
	struct property *prop;
	int ret;

	if (!fixups || !paths)
		return -EINVAL;

	for (prop = fixups->properties; prop; prop = prop->next) {
		struct device_node *base;
		const char *path, *s;
		phandle ph;

		if (!strcmp(prop->name, "name"))
			continue;
		if (of_property_read_string(paths, prop->name, &path)) {
			pr_err("no path for label %s\n", prop->name);
			return -EINVAL;
		}
		base = of_find_node_by_path(path);
		if (!base) {
			pr_err("%s is not in this device tree\n", path);
			return -ENODEV;
		}
		ph = base->phandle;
		if (!ph) {
			if (x2_new_count == X2_MAX_LABELS)
				return -ENOSPC;
			ph = next++;
			x2_new[x2_new_count].np = base;
			x2_new[x2_new_count++].ph = ph;
		}
		for (s = prop->value; s < (char *)prop->value + prop->length;
		     s += strlen(s) + 1) {
			ret = x2_put(root, s, ph);
			if (ret) {
				pr_err("bad reference %s\n", s);
				return ret;
			}
		}
	}
	return 0;
}

static int x2_add(struct device_node *np, bool device)
{
	struct device_node *child;
	int ret;

	/*
	 * Nodes that never become a device of their own (the pin settings) need
	 * this mark, which those present at boot get when their parent's driver
	 * starts. Without it their users wait for them for ever.
	 */
	if (!device)
		fwnode_set_flag(of_fwnode_handle(np), FWNODE_FLAG_NOT_DEVICE);
	ret = of_changeset_attach_node(&x2_changeset, np);
	for (child = np->child; !ret && child; child = child->sibling)
		ret = x2_add(child, device);
	return ret;
}

static int x2_collect(struct device_node *root)
{
	struct device_node *frag, *ov, *target, *np;
	const char *path;
	int ret;

	for (frag = root->child; frag; frag = frag->sibling) {
		if (of_property_read_string(frag, "target-path", &path))
			continue;
		target = of_find_node_by_path(path);
		ov = x2_child(frag, "__overlay__", 11);
		if (!target || !ov)
			return -ENODEV;
		for (np = ov->child; np; np = np->sibling) {
			if (x2_child(target, kbasename(np->full_name),
				     strlen(kbasename(np->full_name)))) {
				pr_err("%pOF has %s already\n", target,
				       kbasename(np->full_name));
				return -EEXIST;
			}
			np->parent = target;
			ret = x2_add(np, of_node_check_flag(target,
							   OF_POPULATED_BUS));
			if (ret)
				return ret;
		}
	}
	return 0;
}

/*
 * gcc_camera_hf_axi_clk never reports that it has stopped, so the clock driver
 * warns with a stack trace each time a camera is closed. sc7280 skips the check
 * for the same clock; the change to gcc-sc7180.c itself needs a new kernel.
 */
static void x2_clock_quirk(void)
{
	struct of_phandle_args spec = {
		.np = of_find_node_by_path("/soc@0/clock-controller@100000"),
		.args_count = 1,
		.args = { GCC_CAMERA_HF_AXI_CLK },
	};
	struct clk *clk = of_clk_get_from_provider(&spec);
	struct clk_hw *hw;

	if (IS_ERR(clk)) {
		pr_warn("camera AXI clock not found\n");
		return;
	}
	hw = __clk_get_hw(clk);
	if (hw && !strcmp(clk_hw_get_name(hw), "gcc_camera_hf_axi_clk") &&
	    to_clk_branch(hw)->halt_check == BRANCH_HALT)
		to_clk_branch(hw)->halt_check = BRANCH_HALT_SKIP;
	else
		pr_warn("camera AXI clock not as expected, left alone\n");
	clk_put(clk);
}

/*
 * After a hibernation the hardware is as the start-up kernel left it, and that
 * kernel knows nothing of the cameras. Two things stay lost, because the kernel
 * takes them for being as it set them:
 *  - the trigger of the camera interrupts. They are short pulses (edge); at the
 *    default, level, they are missed ("VFE reset timeout");
 *  - the settings of the pins made for the cameras: bus, clock, reset. The
 *    sensors do not answer then ("master 0 queue 0 timeout").
 * Both are put back at the end of every sleep, before any driver runs. After an
 * ordinary sleep they are right already and nothing changes.
 */
#define X2_IRQS		11
static int x2_irqs[X2_IRQS];
static int x2_irq_count;

/* sc7180: one page for each pin, the setting at 0, the level driven at 4 */
#define X2_PIN_SIZE	0x1000
static struct x2_pin {
	const char *tile;
	int pin;
	void __iomem *reg;
	u32 ctl, io;
} x2_pins[] = {
	{ "south", 13 }, { "south", 14 },	/* clocks */
	{ "south", 17 }, { "south", 18 },	/* bus, front */
	{ "south", 19 }, { "south", 20 },	/* bus, rear */
	{ "south", 30 }, { "north", 29 },	/* reset, front and rear */
};

static int x2_sleep(void *data)
{
	struct x2_pin *p;

	for (p = x2_pins; p < x2_pins + ARRAY_SIZE(x2_pins); p++) {
		if (!p->reg)
			continue;
		p->ctl = readl(p->reg);
		p->io = readl(p->reg + 4);
	}
	return 0;
}

static void x2_wake(void *data)
{
	struct x2_pin *p;
	int i;

	for (p = x2_pins; p < x2_pins + ARRAY_SIZE(x2_pins); p++) {
		if (!p->reg || readl(p->reg) == p->ctl)
			continue;
		writel(p->io, p->reg + 4);	/* the level before the direction */
		writel(p->ctl, p->reg);
	}
	for (i = 0; i < x2_irq_count; i++)
		irq_set_irq_type(x2_irqs[i], irq_get_trigger_type(x2_irqs[i]));
}

static const struct syscore_ops x2_syscore_ops = {
	.suspend = x2_sleep,
	.resume = x2_wake,
};
static struct syscore x2_syscore = { .ops = &x2_syscore_ops };

static void x2_sleep_init(void)
{
	static const char * const paths[] = {
		"/soc@0/camss@acb3000", "/soc@0/cci@ac4a000",
	};
	struct device_node *np;
	struct resource res;
	struct x2_pin *p;
	int i, n, irq;

	for (i = 0; i < ARRAY_SIZE(paths); i++) {
		np = of_find_node_by_path(paths[i]);
		for (n = 0; np && x2_irq_count < X2_IRQS; n++) {
			irq = of_irq_get(np, n);
			if (irq <= 0)
				break;
			x2_irqs[x2_irq_count++] = irq;
		}
		of_node_put(np);
	}
	if (x2_irq_count != X2_IRQS)
		pr_warn("%d camera interrupts instead of %d\n", x2_irq_count, X2_IRQS);

	np = of_find_node_by_path("/soc@0/pinctrl@3500000");
	for (p = x2_pins; p < x2_pins + ARRAY_SIZE(x2_pins); p++) {
		i = np ? of_property_match_string(np, "reg-names", p->tile) : -1;
		if (i >= 0 && !of_address_to_resource(np, i, &res))
			p->reg = ioremap(res.start + X2_PIN_SIZE * p->pin, 8);
		if (!p->reg)
			pr_warn("pin %d not found, not kept over a hibernation\n", p->pin);
	}
	of_node_put(np);
	register_syscore(&x2_syscore);
}

static int __init x2_camera_dt_init(void)
{
	struct device_node *root = NULL, *np;
	phandle ph;
	void *blob;
	int i, ret;

	if (!of_machine_is_compatible("google,coachz"))
		return -ENODEV;

	for (ph = X2_FIRST_PHANDLE; ph <= X2_LAST_PHANDLE; ph++) {
		np = of_find_node_by_phandle(ph);
		if (np) {
			pr_err("phandle %#x is in use\n", ph);
			of_node_put(np);
			return -EBUSY;
		}
	}

	/* never freed: the nodes point into it */
	blob = kmemdup(x2_camera_dtb, sizeof(x2_camera_dtb), GFP_KERNEL);
	if (!blob)
		return -ENOMEM;
	of_fdt_unflatten_tree(blob, NULL, &root);
	if (!root) {
		kfree(blob);
		return -EINVAL;
	}

	of_changeset_init(&x2_changeset);
	ret = x2_resolve(root);
	if (!ret)
		ret = x2_collect(root);
	if (ret) {
		of_changeset_destroy(&x2_changeset);
		return ret;
	}

	x2_clock_quirk();
	for (i = 0; i < x2_new_count; i++)
		x2_new[i].np->phandle = x2_new[i].ph;

	ret = of_changeset_apply(&x2_changeset);
	if (ret)
		pr_err("adding the nodes failed: %d\n", ret);
	else
		pr_info("camera nodes added\n");
	x2_sleep_init();
	/* on an error too: what was handed out must not go away again */
	return 0;
}
module_init(x2_camera_dt_init);

MODULE_DESCRIPTION("Camera device tree nodes for the HP Chromebook x2 11");
MODULE_LICENSE("GPL");
