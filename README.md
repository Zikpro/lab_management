## Lab Management

Materials testing laboratory management, built on the Frappe Framework and
ERPNext.

A sample arrives, gets a unique number, is tested against a published standard,
is reviewed by someone other than the technician who ran it, and leaves as a
numbered certificate that can be produced years later. Tests run for the
company's own projects post as an internal charge rather than external revenue.

Test methods, their formulas, units and acceptance ranges are held as approved
data, not written into code, so the laboratory manager controls them without a
deployment.

### Installation

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app https://github.com/Zikpro/lab_management
bench --site <site> install-app lab_management
```

### Licence

GPLv3. This application interacts directly with ERPNext and is distributed
under the same licence. See `license.txt`.
